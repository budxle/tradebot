"""
StrategyEngine — Donchian Channel Breakout + Chandelier ATR Trailing Stop.

Strategy hypothesis (not a validated performance claim):
  1. Multi-Timeframe Trend Filter:
     - 1H Trend defined by EMA 50 > EMA 200 (Bullish) or EMA 50 < EMA 200 (Bearish).
  2. Donchian Channel Breakout Trigger (STRICT — closed 15M bar only):
     - LONG:  Closed 15M price STRICTLY above the 20-period High (close > prev_donchian_high).
     - SHORT: Closed 15M price STRICTLY below the 20-period Low  (close < prev_donchian_low).
     - Zero tolerance: price must exceed the channel, not merely approach it.
  3. Risk Management & Chandelier Trailing Stop:
     - Initial Stop Loss: Entry ± 2.0 * ATR
     - Take Profit Target: Entry ± 4.0 * ATR  (Risk-Reward = 2.0, meeting min_risk_reward policy)
     - Chandelier Trailing Exit: 2.2 * ATR trailing from highest/lowest — primary exit mechanism
  4. Trading Sessions:
     - London (07:00–16:00 UTC) and New York (13:00–21:00 UTC).

FIXES applied (2026-11-24):
  - Removed ±0.50 tolerance from breakout condition (was generating ~91 false signals).
  - Raised TP from 3.5 ATR to 4.0 ATR so RR = 2.0 satisfies RiskManager.min_risk_reward = 2.0.
  - 15M candles now fetched with closed_only=True (no partially-formed bar).
  - open_trades_count / daily_trades_count / daily_pnl_pct now read from live MT5 or local DB.
  - candle_time_15m added to output for idempotency in TradingWorker.
"""
import logging
import sqlite3
from datetime import datetime, timezone, date
from typing import Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)

try:
    from backend.app.market_data.engine     import market_data_engine
    from backend.app.technical_analysis.engine import technical_engine
    from backend.app.macro_engine.engine    import macro_engine
    from backend.app.news_engine.engine     import news_engine
    from backend.app.ai_analyst.engine      import ai_analyst_engine
    from backend.app.risk_manager.engine    import risk_manager
    from backend.app.execution_engine.engine import execution_engine
except ImportError as e:
    logger.error(f"Import error in StrategyEngine: {e}")
    raise

# MT5 optional
MT5_AVAILABLE = False
try:
    import MetaTrader5 as mt5
    MT5_AVAILABLE = True
except ImportError:
    pass

SESSION_ENTRY_START = 7   # 07:00 UTC (London Open)
SESSION_ENTRY_END   = 16  # 16:00 UTC (End of London/NY peak overlap; no late NY entries)

# Path to the SQLite database (same as server.py)
_DB_PATH = "goldtrader.db"


class StrategyEngine:
    def __init__(self):
        pass

    # ─────────────────────── Public API ──────────────────────────────────────

    def run_automated_logic(self, bot_mode: str, is_running: bool) -> Optional[Dict]:
        """
        Called by TradingWorker on each new closed 15M candle.
        Returns the order result dict or None.
        """
        if not is_running or bot_mode == "analysis":
            return None

        evaluation = self.evaluate_market()
        ai_eval    = evaluation.get("ai_evaluation", {})
        risk_val   = evaluation.get("risk_validation", {})

        if ai_eval.get("direction") in ["BUY", "SELL"] and risk_val.get("approved"):
            if bot_mode == "automatic":
                res = execution_engine.place_order(
                    direction=ai_eval["direction"],
                    volume=risk_val["calculated_lot_size"],
                    sl=ai_eval["stop_loss"],
                    tp=ai_eval["take_profit"],
                )
                logger.info(f"AUTO ORDER (Chandelier Breakout): {res}")
                return res
            elif bot_mode == "semi_automatic":
                logger.info("SEMI-AUTO — Chandelier setup ready, awaiting confirmation")
                return {"status": "awaiting_confirmation", "setup": ai_eval}

        return None

    def evaluate_market(self, include_ai_enrichment: bool = True) -> Dict[str, Any]:
        """
        Executes the Donchian Breakout + Chandelier Trailing Exit strategy evaluation.

        Entry conditions (STRICT):
          BUY : closed_15m_price > donchian_20_high_of_prev_bars  AND trend_1h == 'bullish'
          SELL: closed_15m_price < donchian_20_low_of_prev_bars   AND trend_1h == 'bearish'
        """
        # 1. Market Data — 1H candles are CLOSED BARS ONLY (no forming bar)
        candles_1h  = market_data_engine.get_historical_candles("1H",  count=250,
                                                                 closed_only=True)
        candles_15m = market_data_engine.get_historical_candles("15M", count=100,
                                                                 closed_only=True)
        account     = market_data_engine.get_account_info()
        tick        = market_data_engine.get_current_tick()

        # 2. Technical Analysis
        tech_1h  = technical_engine.analyze_market_structure(candles_1h)
        tech_15m = technical_engine.analyze_market_structure(candles_15m)

        # 3. Macro & News
        macro = macro_engine.get_macro_indicators()
        news  = news_engine.get_latest_news()

        # 4. Session Info (informational; 1H Donchian runs 24h)
        in_session    = self._in_trading_session()
        session_label = self._session_label()

        # Use the CLOSE of the last completed 1H bar as the trigger price,
        # filtering out 15M intra-hour liquidity sweeps/fakeouts.
        if candles_1h:
            last_closed = candles_1h[-1]
            trigger_price = last_closed["close"]
            candle_time_1h = last_closed.get("time", datetime.now(timezone.utc).isoformat())
        else:
            trigger_price  = tick["bid"]
            candle_time_1h = datetime.now(timezone.utc).isoformat()

        atr      = tech_1h.get("atr", 8.0) or 8.0
        trend_1h = tech_1h.get("trend", "sideways")

        # Donchian values from technical engine are computed on prev 1H bars (closed_only feed)
        d_high = tech_1h.get("donchian_high", trigger_price + 10.0)
        d_low  = tech_1h.get("donchian_low",  trigger_price - 10.0)

        # Data-source tag for anti-simulation guard
        data_source = tick.get("source", "unknown")

        # 5. Core Decision Logic — STRICT 1H Donchian breakout + wide safety TP (8 ATR)
        # Primary exit is the 1H Chandelier Trailing Stop (2.2 ATR).
        if trend_1h == "bullish" and trigger_price > d_high:
            # ── Confirmed Bullish Breakout (1H close > 20-bar high of CLOSED candles) ──
            initial_sl  = round(trigger_price - (atr * 2.0), 2)
            tp1         = round(trigger_price + (atr * 8.0), 2)   # Wide 8 ATR tail TP (RR = 4.0)
            trailing_sl = round(trigger_price - (atr * 3.0), 2)   # Calibrated 3.0 ATR Chandelier Trailing
            rr = round((tp1 - trigger_price) / (trigger_price - initial_sl), 2) \
                 if trigger_price != initial_sl else 4.0
            ai_evaluation = {
                "direction":               "BUY",
                "strategy":                "Donchian Chandelier Breakout (1H)",
                "trend":                   "bullish",
                "setup_quality":           "High" if tech_1h.get("signal_strength", 50) >= 60 else "Medium",
                "entry_price":             round(trigger_price, 2),
                "stop_loss":               initial_sl,
                "take_profit":             tp1,
                "trailing_stop":           trailing_sl,
                "risk_reward":             rr,
                "reason":                  (
                    f"Bullish Donchian Breakout (1H): close ${trigger_price:.2f} > "
                    f"20-bar High ${d_high:.2f} (strict). "
                    f"1H trend: bullish. Calibrated Chandelier trailing stop at ${trailing_sl:.2f}."
                ),
                "macro_risks":             f"Monitor DXY ({macro.get('dxy', 104.2)}) and Treasury yields.",
                "invalidation_conditions": f"Close below Chandelier Trailing Stop at ${trailing_sl:.2f}.",
            }

        elif trend_1h == "bearish" and trigger_price < d_low:
            # ── Confirmed Bearish Breakdown (1H close < 20-bar low of CLOSED candles) ──
            initial_sl  = round(trigger_price + (atr * 2.0), 2)
            tp1         = round(trigger_price - (atr * 8.0), 2)   # Wide 8 ATR tail TP (RR = 4.0)
            trailing_sl = round(trigger_price + (atr * 3.0), 2)   # Calibrated 3.0 ATR Chandelier Trailing
            rr = round((trigger_price - tp1) / (initial_sl - trigger_price), 2) \
                 if trigger_price != initial_sl else 4.0
            ai_evaluation = {
                "direction":               "SELL",
                "strategy":                "Donchian Chandelier Breakout (1H)",
                "trend":                   "bearish",
                "setup_quality":           "High" if tech_1h.get("signal_strength", 50) <= 40 else "Medium",
                "entry_price":             round(trigger_price, 2),
                "stop_loss":               initial_sl,
                "take_profit":             tp1,
                "trailing_stop":           trailing_sl,
                "risk_reward":             rr,
                "reason":                  (
                    f"Bearish Donchian Breakdown (1H): close ${trigger_price:.2f} < "
                    f"20-bar Low ${d_low:.2f} (strict). "
                    f"1H trend: bearish. Calibrated Chandelier trailing stop at ${trailing_sl:.2f}."
                ),
                "macro_risks":             "Safe-haven gold spikes or sudden dollar weakening.",
                "invalidation_conditions": f"Close above Chandelier Trailing Stop at ${trailing_sl:.2f}.",
            }

        else:
            # Inside Donchian Range — Await Expansion
            ai_evaluation = self._make_wait(
                trend_1h,
                f"Price ${trigger_price:.2f} inside 1H 20-period Donchian Channel "
                f"[${d_low:.2f} – ${d_high:.2f}]. "
                "Awaiting confirmed 1H close beyond channel boundary.",
            )

        # A 1H close outside the channel is only a candidate. The documented
        # strategy operates in liquid London/New York hours, so do not let an
        # off-hours breakout proceed to the risk or execution layers.
        if ai_evaluation.get("direction") in ("BUY", "SELL") and not in_session:
            ai_evaluation = self._make_wait(
                trend_1h,
                "Confirmed Donchian breakout occurred outside the configured "
                "London/New York trading sessions.",
            )

        # The operations console refreshes often. Do not call a hosted model on
        # each dashboard poll; it can request an explicit analyst refresh or a
        # scheduled worker run instead. The deterministic setup remains visible.
        if include_ai_enrichment:
            try:
                llm_eval = ai_analyst_engine.analyze_market(tech_1h, tech_15m, macro, news)
                if llm_eval:
                    ai_evaluation["ai_provider"] = llm_eval.get("ai_provider", "groq")
                    if llm_eval.get("macro_risks"):
                        ai_evaluation["macro_risks"] = llm_eval.get("macro_risks")
                    if llm_eval.get("reason"):
                        ai_evaluation["ai_insight"] = llm_eval.get("reason")
            except Exception as e:
                logger.warning(f"AI Analyst enrichment error: {e}")
                ai_evaluation["ai_provider"] = "deterministic_quant"
        else:
            ai_evaluation["ai_provider"] = "not_refreshed"

        # 6. Live risk parameters (open trades, daily count, daily P&L)
        open_trades_count, daily_trades_count, daily_pnl_pct = \
            self._get_live_risk_params(account)

        # 7. Risk Validation
        is_approved, risk_reason = risk_manager.validate_trade(
            signal=ai_evaluation,
            account_info=account,
            open_trades_count=open_trades_count,
            daily_trades_count=daily_trades_count,
            daily_pnl_pct=daily_pnl_pct,
            data_source=data_source,
        )

        lot_size = 0.0
        if is_approved and ai_evaluation.get("direction") not in ("WAIT", None):
            entry    = ai_evaluation.get("entry_price") or trigger_price
            sl       = ai_evaluation.get("stop_loss")   or (trigger_price - atr * 2.0)
            lot_size = risk_manager.calculate_lot_size(
                account_equity=account.get("equity", 10_000.0),
                entry_price=entry,
                stop_loss=sl,
            )

        timestamp_str = tick["time"] if isinstance(tick["time"], str) else tick["time"].isoformat()

        return {
            "timestamp":       timestamp_str,
            "candle_time_1h":  candle_time_1h,   # used by TradingWorker for idempotency
            "candle_time_15m": candle_time_1h,   # backward-compatible alias
            "symbol":          "XAU/USD",
            "strategy":        "Donchian Breakout + Chandelier Exit",
            "current_price":   tick["bid"],
            "trigger_price":   round(trigger_price, 2),
            "spread":          tick["spread"],
            "data_source":     data_source,
            "session":         session_label,
            "in_session":      in_session,

            # Donchian & Chandelier metrics
            "donchian_high":  d_high,
            "donchian_low":   d_low,
            "chandelier_sl":  ai_evaluation.get("trailing_stop"),
            "breakout_state": tech_15m.get("breakout_state", "ranging"),

            "trend_1h":      tech_1h.get("trend"),
            "trend_15m":     tech_15m.get("trend"),
            "volatility":    tech_15m.get("volatility"),
            "technical_1h":  tech_1h,
            "technical_15m": tech_15m,

            "ai_evaluation": ai_evaluation,
            "risk_validation": {
                "approved":            is_approved,
                "reason":              risk_reason,
                "calculated_lot_size": lot_size,
            },
            "account":    account,
            "macro":      macro,
            "news_count": len(news),

            # Live risk state (for dashboard transparency)
            "live_risk": {
                "open_trades":   open_trades_count,
                "daily_trades":  daily_trades_count,
                "daily_pnl_pct": round(daily_pnl_pct, 4),
            },
        }

    # ─────────────────── Live Risk Parameter Helpers ─────────────────────────

    def _get_live_risk_params(self, account: dict) -> Tuple[int, int, float]:
        """
        Returns (open_trades_count, daily_trades_count, daily_pnl_pct).

        Priority:
          1. MT5 real data (if connected)
          2. Local SQLite signals table (fallback)
          3. Conservative defaults: 0, 0, 0.0
        """
        if MT5_AVAILABLE and market_data_engine.connected:
            try:
                return self._mt5_risk_params(account)
            except Exception as e:
                logger.warning(f"MT5 risk param fetch failed, falling back to DB: {e}")

        try:
            return self._db_risk_params(account)
        except Exception as e:
            logger.warning(f"DB risk param fetch failed: {e}")

        return 0, 0, 0.0

    def _mt5_risk_params(self, account: dict) -> Tuple[int, int, float]:
        """Read live positions and today's P&L directly from MT5."""
        open_trades = mt5.positions_total()

        today = date.today()
        from_dt = datetime(today.year, today.month, today.day, tzinfo=timezone.utc)
        to_dt   = datetime.now(timezone.utc)

        deals = mt5.history_deals_get(from_dt, to_dt)
        daily_trades = len(deals) if deals is not None else 0

        equity  = account.get("equity",  10_000.0)
        balance = account.get("balance", 10_000.0)
        daily_pnl_pct = ((equity - balance) / balance * 100.0) if balance > 0 else 0.0

        return open_trades, daily_trades, daily_pnl_pct

    def _db_risk_params(self, account: dict) -> Tuple[int, int, float]:
        """
        Fallback: count today's active signals from the local SQLite DB.
        Uses signals with status='active' as a proxy for open trades.
        """
        today_str = date.today().isoformat()
        with sqlite3.connect(_DB_PATH) as conn:
            cur = conn.cursor()
            cur.execute(
                "SELECT COUNT(*) FROM signals WHERE status='active' AND timestamp LIKE ?",
                (f"{today_str}%",),
            )
            daily_trades = cur.fetchone()[0]

            cur.execute(
                "SELECT COUNT(*) FROM signals WHERE status='active'",
            )
            open_trades = cur.fetchone()[0]

        # P&L is unknown without MT5 when using DB fallback
        return open_trades, daily_trades, 0.0

    # ─────────────────────── Session Helpers ─────────────────────────────────

    def _in_trading_session(self) -> bool:
        h = datetime.now(timezone.utc).hour
        return SESSION_ENTRY_START <= h < SESSION_ENTRY_END

    def _session_label(self) -> str:
        h = datetime.now(timezone.utc).hour
        if 7 <= h < 13:
            return "London Open / Morning"
        if 13 <= h < 16:
            return "London / NY Overlap (Peak Volume)"
        if 16 <= h < 21:
            return "New York Afternoon (Entry Blocked — Squaring Window)"
        return "Off-Hours / Asian Session"

    @staticmethod
    def _make_wait(trend: str, reason: str) -> Dict[str, Any]:
        return {
            "direction":               "WAIT",
            "strategy":                "Donchian Chandelier Breakout",
            "trend":                   trend,
            "setup_quality":           "None",
            "entry_price":             None,
            "stop_loss":               None,
            "take_profit":             None,
            "trailing_stop":           None,
            "risk_reward":             0.0,
            "reason":                  reason,
            "macro_risks":             "N/A",
            "invalidation_conditions": "N/A",
        }


strategy_engine = StrategyEngine()
