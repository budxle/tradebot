"""Bias-aware research backtester for the Donchian/Chandelier hypothesis.

This module is intentionally conservative. A signal formed on a completed bar
is filled at the next bar's open, bid/ask costs are charged at both sides, and
a protective stop can be hit by an intrabar high/low. It is an in-sample
research tool, not evidence that a strategy has a tradable edge.
"""
import logging
import math
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

try:
    from backend.app.technical_analysis.engine import technical_engine
except ImportError:
    technical_engine = None


class BacktestEngine:
    """Run a single-position, next-bar-fill simulation with adverse costs."""

    def __init__(
        self,
        initial_capital: float = 10_000.0,
        spread_pips: float = 0.30,
        risk_per_trade_pct: float = 0.5,
        slippage_price: float = 0.05,
        commission_per_lot: float = 7.0,
        restrict_entry_sessions: bool = True,
        ema_fast_period: int = 50,
        ema_slow_period: int = 200,
        donchian_period: int = 20,
        initial_stop_atr: float = 2.0,
        trailing_stop_atr: float = 3.0,
        take_profit_atr: Optional[float] = None,
    ):
        self.initial_capital = initial_capital
        # Historical callers use this name, but the unit is USD per ounce.
        self.spread_price = max(0.0, spread_pips)
        self.risk_per_trade_pct = risk_per_trade_pct
        self.slippage_price = max(0.0, slippage_price)
        self.commission_per_lot = max(0.0, commission_per_lot)
        self.restrict_entry_sessions = restrict_entry_sessions
        if ema_fast_period < 2 or ema_slow_period <= ema_fast_period:
            raise ValueError("EMA periods must satisfy 2 <= fast < slow.")
        if donchian_period < 2:
            raise ValueError("Donchian period must be at least 2.")
        if initial_stop_atr <= 0 or trailing_stop_atr <= 0:
            raise ValueError("ATR stop multiples must be positive.")
        if take_profit_atr is not None and take_profit_atr <= 0:
            raise ValueError("Take-profit ATR multiple must be positive or None.")
        self.ema_fast_period = ema_fast_period
        self.ema_slow_period = ema_slow_period
        self.donchian_period = donchian_period
        self.initial_stop_atr = initial_stop_atr
        self.trailing_stop_atr = trailing_stop_atr
        self.take_profit_atr = take_profit_atr
        self.contract_size = 100.0

    def run_backtest(
        self,
        candles: List[Dict[str, Any]],
        strategy_type: str = "chandelier_breakout",
        include_all_trades: bool = False,
    ) -> Dict[str, Any]:
        """Backtest only information available at each decision point.

        ``strategy_type`` remains for API compatibility. A close-based breakout
        at bar *t* can first trade at the open of bar *t+1*. Trailing-stop
        updates made during a bar become active on the following bar.
        """
        warmup = max(self.ema_slow_period, self.donchian_period, 14)
        if not candles or len(candles) <= warmup:
            return {
                "error": (
                    f"Insufficient historical data (need > {warmup} candles for "
                    "configured indicators and a next-bar fill)."
                )
            }
        if technical_engine is None:
            return {"error": "Technical analysis engine is unavailable."}

        closes = [float(c["close"]) for c in candles]
        highs = [float(c["high"]) for c in candles]
        lows = [float(c["low"]) for c in candles]
        opens = [float(c["open"]) for c in candles]

        ema_fast_series = technical_engine.calculate_ema(closes, self.ema_fast_period)
        ema_slow_series = technical_engine.calculate_ema(closes, self.ema_slow_period)
        atr_series = technical_engine.calculate_atr(highs, lows, closes, 14)

        capital = self.initial_capital
        equity_curve = [capital]
        trade_returns: List[float] = []
        trades: List[Dict[str, Any]] = []

        pos = 0  # 0=flat, 1=long, -1=short
        entry_price = stop_price = take_profit_price = lot_size = 0.0
        highest_since_entry = lowest_since_entry = 0.0
        entry_time: Optional[Any] = None
        entry_capital = capital
        pending_order: Optional[Dict[str, Any]] = None
        half_spread = self.spread_price / 2.0

        def close_position(exit_price: float, exit_time: Any, reason: str) -> None:
            """Book one completed trade using the current conservative quote."""
            nonlocal capital, pos, entry_price, stop_price, take_profit_price, lot_size
            nonlocal highest_since_entry, lowest_since_entry, entry_time

            gross_pnl = (
                (exit_price - entry_price) * lot_size * self.contract_size
                if pos == 1
                else (entry_price - exit_price) * lot_size * self.contract_size
            )
            commission = 2.0 * self.commission_per_lot * lot_size
            pnl = gross_pnl - commission
            trade_return = pnl / entry_capital if entry_capital > 0 else 0.0
            trade_returns.append(trade_return)
            trades.append(
                {
                    "type": "BUY" if pos == 1 else "SELL",
                    "entry": round(entry_price, 2),
                    "exit": round(exit_price, 2),
                    "pnl": round(pnl, 2),
                    "gross_pnl": round(gross_pnl, 2),
                    "commission": round(commission, 2),
                    "return_pct": round(trade_return * 100.0, 6),
                    "result": "win" if pnl > 0 else "loss",
                    "entry_time": entry_time,
                    "exit_time": exit_time,
                    "exit_reason": reason,
                }
            )
            capital += pnl
            pos = 0
            entry_price = stop_price = take_profit_price = lot_size = 0.0
            highest_since_entry = lowest_since_entry = 0.0
            entry_time = None

        for i in range(warmup, len(candles)):
            candle = candles[i]
            # The current bar is not available when managing the stop.
            management_atr = max(float(atr_series[i - 1]), 0.01)

            if pending_order is not None:
                direction = pending_order["direction"]
                signal_atr = pending_order["atr"]
                # A long pays ask plus adverse slippage; a short sells bid minus
                # adverse slippage. Stops are set from the actual fill.
                if direction == "BUY":
                    pos = 1
                    entry_price = opens[i] + half_spread + self.slippage_price
                    stop_price = entry_price - (self.initial_stop_atr * signal_atr)
                    take_profit_price = (
                        entry_price + (self.take_profit_atr * signal_atr)
                        if self.take_profit_atr is not None else float("inf")
                    )
                else:
                    pos = -1
                    entry_price = opens[i] - half_spread - self.slippage_price
                    stop_price = entry_price + (self.initial_stop_atr * signal_atr)
                    take_profit_price = (
                        entry_price - (self.take_profit_atr * signal_atr)
                        if self.take_profit_atr is not None else float("-inf")
                    )

                risk_usd = capital * (self.risk_per_trade_pct / 100.0)
                risk_per_lot = (
                    abs(entry_price - stop_price) * self.contract_size
                    + (2.0 * self.commission_per_lot)
                )
                lot_size = max(0.01, min(round(risk_usd / risk_per_lot, 2), 10.0))
                highest_since_entry = opens[i]
                lowest_since_entry = opens[i]
                entry_time = candle.get("time", i)
                entry_capital = capital
                pending_order = None

            # Check the old stop before raising/lowering it with this bar's
            # range. This avoids impossible intrabar sequencing assumptions.
            if pos == 1:
                bid_open = opens[i] - half_spread
                bid_low = lows[i] - half_spread
                bid_high = highs[i] - half_spread
                if bid_low <= stop_price:
                    close_position(
                        min(bid_open, stop_price) - self.slippage_price,
                        candle.get("time", i),
                        "protective_stop",
                    )
                elif bid_high >= take_profit_price:
                    close_position(
                        take_profit_price - self.slippage_price,
                        candle.get("time", i),
                        "take_profit",
                    )
                else:
                    highest_since_entry = max(highest_since_entry, highs[i])
                    stop_price = max(
                        stop_price, highest_since_entry - (self.trailing_stop_atr * management_atr)
                    )

            elif pos == -1:
                ask_open = opens[i] + half_spread
                ask_high = highs[i] + half_spread
                ask_low = lows[i] + half_spread
                if ask_high >= stop_price:
                    close_position(
                        max(ask_open, stop_price) + self.slippage_price,
                        candle.get("time", i),
                        "protective_stop",
                    )
                elif ask_low <= take_profit_price:
                    close_position(
                        take_profit_price + self.slippage_price,
                        candle.get("time", i),
                        "take_profit",
                    )
                else:
                    lowest_since_entry = min(lowest_since_entry, lows[i])
                    stop_price = min(
                        stop_price, lowest_since_entry + (self.trailing_stop_atr * management_atr)
                    )

            # Include a conservative intrabar mark in drawdown calculations.
            if pos == 1:
                close_mark = closes[i] - half_spread
                worst_mark = lows[i] - half_spread - self.slippage_price
                equity_curve.extend([
                    capital + (close_mark - entry_price) * lot_size * self.contract_size,
                    capital + (worst_mark - entry_price) * lot_size * self.contract_size,
                ])
            elif pos == -1:
                close_mark = closes[i] + half_spread
                worst_mark = highs[i] + half_spread + self.slippage_price
                equity_curve.extend([
                    capital + (entry_price - close_mark) * lot_size * self.contract_size,
                    capital + (entry_price - worst_mark) * lot_size * self.contract_size,
                ])
            else:
                equity_curve.append(capital)

            # Signal on the completed close, fill at the next bar's open.
            if (
                pos == 0
                and pending_order is None
                and i < len(candles) - 1
                and self._can_open_at(candle.get("time"), candles[i + 1].get("time"))
            ):
                atr = max(float(atr_series[i]), 0.01)
                previous_high = max(highs[i - self.donchian_period:i])
                previous_low = min(lows[i - self.donchian_period:i])
                if closes[i] > previous_high and ema_fast_series[i] > ema_slow_series[i]:
                    pending_order = {"direction": "BUY", "atr": atr}
                elif closes[i] < previous_low and ema_fast_series[i] < ema_slow_series[i]:
                    pending_order = {"direction": "SELL", "atr": atr}

        # Unrealized P&L must never be silently omitted from the report.
        if pos == 1:
            close_position(
                closes[-1] - half_spread - self.slippage_price,
                candles[-1].get("time", len(candles) - 1),
                "end_of_data",
            )
        elif pos == -1:
            close_position(
                closes[-1] + half_spread + self.slippage_price,
                candles[-1].get("time", len(candles) - 1),
                "end_of_data",
            )

        return self._result(
            capital, equity_curve, trade_returns, trades, include_all_trades
        )

    def _result(
        self,
        capital: float,
        equity_curve: List[float],
        trade_returns: List[float],
        trades: List[Dict[str, Any]],
        include_all_trades: bool,
    ) -> Dict[str, Any]:
        net_profit = capital - self.initial_capital
        winners = [trade for trade in trades if trade["pnl"] > 0]
        losers = [trade for trade in trades if trade["pnl"] <= 0]
        gross_profit = sum(trade["pnl"] for trade in winners)
        gross_loss = abs(sum(trade["pnl"] for trade in losers))
        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss else 0.0
        win_rate = len(winners) / len(trades) * 100 if trades else 0.0

        peak = equity_curve[0]
        max_dd = 0.0
        for equity in equity_curve:
            peak = max(peak, equity)
            if peak > 0:
                max_dd = max(max_dd, (peak - equity) / peak * 100)

        result = {
            "strategy": "Donchian Breakout + Chandelier Trailing Exit",
            "validation_status": "IN_SAMPLE_RESEARCH_ONLY",
            "initial_capital": self.initial_capital,
            "final_capital": round(capital, 2),
            "net_profit": round(net_profit, 2),
            "return_pct": round(net_profit / self.initial_capital * 100, 2),
            "total_trades": len(trades),
            "winning_trades": len(winners),
            "losing_trades": len(losers),
            "win_rate": round(win_rate, 2),
            "profit_factor": profit_factor,
            "max_drawdown_pct": round(max_dd, 2),
            # These are per-trade statistics, deliberately not annualized.
            "sharpe_ratio": self._trade_sharpe(trade_returns),
            "sortino_ratio": self._trade_sortino(trade_returns),
            "max_consecutive_losses": self._max_consec_loss(trades),
            "avg_win": round(gross_profit / len(winners), 2) if winners else 0.0,
            "avg_loss": round(gross_loss / len(losers), 2) if losers else 0.0,
            "execution_assumptions": {
                "fill": "next_bar_open",
                "spread_usd_per_oz": self.spread_price,
                "adverse_slippage_usd_per_oz_per_side": self.slippage_price,
                "round_trip_commission_usd_per_lot": round(2.0 * self.commission_per_lot, 2),
                "intrabar_stop_policy": "prior_stop_only_then_trail_for_next_bar",
                "ema_fast_period": self.ema_fast_period,
                "ema_slow_period": self.ema_slow_period,
                "donchian_period": self.donchian_period,
                "initial_stop_atr": self.initial_stop_atr,
                "trailing_stop_atr": self.trailing_stop_atr,
                "take_profit_multiple_atr": self.take_profit_atr,
                "entry_sessions_utc": "07:00-21:00" if self.restrict_entry_sessions else "unrestricted",
            },
            "trades": trades[-10:],
        }
        if include_all_trades:
            result["all_trades"] = trades
        return result

    @staticmethod
    def _trade_sharpe(returns: List[float]) -> float:
        if len(returns) < 2:
            return 0.0
        mean = sum(returns) / len(returns)
        std = math.sqrt(sum((value - mean) ** 2 for value in returns) / (len(returns) - 1))
        return round(mean / std, 3) if std else 0.0

    @staticmethod
    def _trade_sortino(returns: List[float]) -> float:
        if len(returns) < 2:
            return 0.0
        downside = [value for value in returns if value < 0]
        if not downside:
            return 0.0
        mean = sum(returns) / len(returns)
        downside_std = math.sqrt(sum(value ** 2 for value in downside) / len(downside))
        return round(mean / downside_std, 3) if downside_std else 0.0

    @staticmethod
    def _max_consec_loss(trades: List[Dict[str, Any]]) -> int:
        streak = max_streak = 0
        for trade in trades:
            if trade["pnl"] <= 0:
                streak += 1
                max_streak = max(max_streak, streak)
            else:
                streak = 0
        return max_streak

    def _can_open_at(self, signal_time: Any, fill_time: Any) -> bool:
        """Match StrategyEngine's London/New York UTC entry gate, fail-closed."""
        if not self.restrict_entry_sessions:
            return True
        return self._is_liquid_session(signal_time) and self._is_liquid_session(fill_time)

    @staticmethod
    def _is_liquid_session(value: Any) -> bool:
        if not isinstance(value, str):
            return False
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            hour = parsed.astimezone(timezone.utc).hour
            # Institutional entry window: London open through NY overlap (07:00–16:00 UTC).
            # Cuts off entries before low-liquidity NY afternoon / squaring (16:00+ UTC).
            return 7 <= hour < 16
        except ValueError:
            return False


backtest_engine = BacktestEngine()
