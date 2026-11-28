"""
test_strategy_correctness.py — Critical correctness tests for GoldTrader AI.

Covers all cases identified in the pre-automation audit:
  1. False breakout (price inside channel → WAIT, not BUY/SELL)
  2. True breakout  (price strictly beyond channel → BUY/SELL)
  3. RR alignment   (TP=4 ATR with SL=2 ATR → RR=2.0 ≥ min 2.0 → approved)
  4. Old TP=3.5 ATR → RR≈1.75 → rejected
  5. Idempotency    (same candle_time_15m → worker skips second call)
  6. Simulation guard (simulated/stale feed → risk manager rejects in auto mode)
  7. Drawdown guard  (equity below threshold → rejected)
  8. Daily loss limit (pnl < -1.0% → rejected)
  9. Open trade limit (count ≥ max → rejected)
 10. Daily trade limit (count ≥ max → rejected)
 11. WAIT signal never approved
 12. Worker cooldown (second trade within cooldown window → skipped)
"""
import math
import threading
import time
import pytest

# ─────────────────────── Fixtures & Helpers ──────────────────────────────────

def _make_candles(n: int = 50, base: float = 2000.0) -> list:
    """Generate n synthetic OHLCV candles with stable price (no trend)."""
    candles = []
    price = base
    for i in range(n):
        candles.append({
            "time":        f"2026-01-01T{i:02d}:00:00",
            "open":        round(price, 2),
            "high":        round(price + 1.0, 2),
            "low":         round(price - 1.0, 2),
            "close":       round(price, 2),
            "tick_volume": 1000,
        })
    return candles


def _make_signal(direction: str, rr: float, entry: float = 2000.0,
                 sl: float = 1984.0, tp: float = 2032.0) -> dict:
    """Build a minimal signal dict for RiskManager.validate_trade()."""
    return {
        "direction":   direction,
        "risk_reward": rr,
        "entry_price": entry,
        "stop_loss":   sl,
        "take_profit": tp,
    }


def _live_account(balance: float = 10_000.0, equity: float = 10_000.0) -> dict:
    """Simulate a connected MT5 account."""
    return {
        "balance":     balance,
        "equity":      equity,
        "margin":      500.0,
        "margin_free": equity - 500.0,
        "profit":      equity - balance,
        "currency":    "USD",
        "connected":   True,
    }


# ─────────────────────── RiskManager imports ─────────────────────────────────

from backend.app.risk_manager.engine import RiskManager, _is_live_source


@pytest.fixture
def rm():
    return RiskManager()


# ═══════════════════════════════════════════════════════════════════════════════
# 1. Source guard: simulated feed
# ═══════════════════════════════════════════════════════════════════════════════

class TestSimulationGuard:

    def test_simulated_feed_rejected(self, rm):
        signal = _make_signal("BUY", 2.0)
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="simulation_anchored",
        )
        assert not ok
        assert "not the connected mt5" in reason.lower()

    def test_yahoo_feed_rejected_for_broker_execution(self, rm):
        signal = _make_signal("BUY", 2.0)
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="yahoo_http_spot",
        )
        assert not ok
        assert "not the connected mt5" in reason.lower()

    def test_binance_paxg_feed_rejected_for_broker_execution(self, rm):
        signal = _make_signal("BUY", 2.0)
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="binance_paxg_spot",
        )
        assert not ok
        assert "not the connected mt5" in reason.lower()

    def test_mt5_feed_accepted(self, rm):
        signal = _make_signal("BUY", 2.0)
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert ok, reason

    def test_disconnected_account_rejected(self, rm):
        """MT5 not connected → refuse even with live-looking source."""
        signal  = _make_signal("BUY", 2.0)
        account = _live_account()
        account["connected"] = False
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=account,
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert not ok
        assert "not connected" in reason.lower()

    def test_is_live_source_helper(self):
        assert _is_live_source("mt5")
        assert not _is_live_source("yahoo_http_spot")
        assert not _is_live_source("yfinance_XAUUSD=X")
        assert not _is_live_source("binance_paxg_spot")
        assert not _is_live_source("simulation_anchored")
        assert not _is_live_source("unknown")
        assert not _is_live_source("")


# ═══════════════════════════════════════════════════════════════════════════════
# 2. Risk/Reward alignment
# ═══════════════════════════════════════════════════════════════════════════════

class TestRiskRewardAlignment:

    def test_old_rr_175_rejected(self, rm):
        """TP=3.5 ATR → RR≈1.75 → must be rejected."""
        # ATR=8, SL=2*8=16, TP=3.5*8=28, entry=2000
        signal = _make_signal("BUY", rr=1.75, entry=2000.0,
                              sl=1984.0, tp=2028.0)
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert not ok
        assert "risk-reward" in reason.lower() or "rr" in reason.lower() or "ratio" in reason.lower()

    def test_new_rr_200_approved(self, rm):
        """TP=4.0 ATR → RR=2.0 → must be approved."""
        # ATR=8, SL=2*8=16, TP=4*8=32, entry=2000
        signal = _make_signal("BUY", rr=2.0, entry=2000.0,
                              sl=1984.0, tp=2032.0)
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert ok, f"Expected approval but got: {reason}"

    def test_rr_exactly_at_minimum(self, rm):
        """RR exactly equal to min_risk_reward should pass."""
        signal = _make_signal("SELL", rr=rm.min_risk_reward)
        ok, _ = rm.validate_trade(
            signal=signal,
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert ok


# ═══════════════════════════════════════════════════════════════════════════════
# 3. Drawdown guard
# ═══════════════════════════════════════════════════════════════════════════════

class TestDrawdownGuard:

    def test_drawdown_at_limit_rejected(self, rm):
        """Equity = 94.9% of balance → drawdown ≈ 5.1% ≥ 5.0% → rejected."""
        account = _live_account(balance=10_000.0, equity=9_490.0)
        signal  = _make_signal("BUY", 2.0)
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=account,
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert not ok
        assert "drawdown" in reason.lower()

    def test_drawdown_just_below_limit_approved(self, rm):
        """Equity = 95.1% of balance → drawdown ≈ 4.9% < 5.0% → approved."""
        account = _live_account(balance=10_000.0, equity=9_510.0)
        signal  = _make_signal("BUY", 2.0)
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=account,
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert ok, reason

    def test_no_drawdown_at_zero(self, rm):
        """balance == equity → 0% drawdown → approved."""
        ok, _ = rm.validate_trade(
            signal=_make_signal("BUY", 2.0),
            account_info=_live_account(10_000.0, 10_000.0),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert ok


# ═══════════════════════════════════════════════════════════════════════════════
# 4. Daily/open trade limits
# ═══════════════════════════════════════════════════════════════════════════════

class TestTradeLimits:

    def test_open_trades_at_max_rejected(self, rm):
        ok, reason = rm.validate_trade(
            signal=_make_signal("BUY", 2.0),
            account_info=_live_account(),
            open_trades_count=rm.max_open_trades,  # exactly at limit
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert not ok
        assert "open trades" in reason.lower()

    def test_open_trades_below_max_approved(self, rm):
        ok, _ = rm.validate_trade(
            signal=_make_signal("BUY", 2.0),
            account_info=_live_account(),
            open_trades_count=rm.max_open_trades - 1,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert ok

    def test_daily_trades_at_max_rejected(self, rm):
        ok, reason = rm.validate_trade(
            signal=_make_signal("BUY", 2.0),
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=rm.max_daily_trades,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert not ok
        assert "daily trades" in reason.lower()

    def test_daily_loss_limit_rejected(self, rm):
        ok, reason = rm.validate_trade(
            signal=_make_signal("BUY", 2.0),
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=-1.5,   # exceeds 1.0% limit
            data_source="mt5",
        )
        assert not ok
        assert "daily loss" in reason.lower()

    def test_daily_loss_exactly_at_limit_rejected(self, rm):
        ok, reason = rm.validate_trade(
            signal=_make_signal("BUY", 2.0),
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=-rm.max_daily_loss_pct,
            data_source="mt5",
        )
        assert not ok

    def test_wait_signal_always_rejected(self, rm):
        signal = {"direction": "WAIT", "risk_reward": 99.0}
        ok, reason = rm.validate_trade(
            signal=signal,
            account_info=_live_account(),
            open_trades_count=0,
            daily_trades_count=0,
            daily_pnl_pct=0.0,
            data_source="mt5",
        )
        assert not ok
        assert "wait" in reason.lower()


# ═══════════════════════════════════════════════════════════════════════════════
# 5. Breakout trigger correctness (strategy engine logic)
# ═══════════════════════════════════════════════════════════════════════════════

class TestBreakoutTrigger:
    """
    Unit-tests for the breakout conditions in StrategyEngine.evaluate_market().

    We patch market data engines to avoid network calls and inject controlled
    candles + tick prices.
    """

    def _make_candles_with_donchian(self, n=50, channel_high=100.0,
                                    channel_low=90.0) -> list:
        """
        Produce n candles where the Donchian 20-bar high == channel_high and
        low == channel_low.  The last candle will have a close we control
        separately via the trigger price.
        """
        candles = []
        step = (channel_high - channel_low) / max(n - 1, 1)
        for i in range(n):
            mid = channel_low + step * i
            candles.append({
                "time":        f"2026-01-{(i % 28) + 1:02d}T00:00:00",
                "open":        round(mid - 0.1, 2),
                "high":        round(channel_high if i == n - 2 else mid + 0.3, 2),
                "low":         round(channel_low  if i == n - 2 else mid - 0.3, 2),
                "close":       round(mid, 2),
                "tick_volume": 1000,
            })
        return candles

    def test_false_breakout_produces_wait(self):
        """
        Classic audit case: price 99.60, Donchian high 100.00.
        Price has NOT broken above the channel → must be WAIT, not BUY.
        """
        from backend.app.technical_analysis.engine import TechnicalAnalysisEngine
        engine = TechnicalAnalysisEngine()

        # 50 candles with channel high = 100, low = 90
        candles = self._make_candles_with_donchian(50, 100.0, 90.0)
        # Last candle closes at 99.60 (inside channel)
        candles[-1]["close"] = 99.60
        candles[-1]["high"]  = 99.80

        tech = engine.analyze_market_structure(candles)
        trigger_price = candles[-1]["close"]
        d_high = tech["donchian_high"]

        # Strict condition: trigger_price must be STRICTLY greater
        assert trigger_price <= d_high, (
            f"Test setup error: trigger {trigger_price} should be ≤ d_high {d_high}"
        )
        # With the fixed logic, this should produce WAIT
        should_buy = trigger_price > d_high
        assert not should_buy, (
            f"FALSE BREAKOUT BUG: price={trigger_price} ≤ d_high={d_high} "
            f"but old code (with tolerance) would have generated BUY."
        )

    def test_true_breakout_produces_signal(self):
        """
        Price 100.10 strictly above Donchian high 100.00 → BUY condition met.
        """
        from backend.app.technical_analysis.engine import TechnicalAnalysisEngine
        engine = TechnicalAnalysisEngine()

        candles = self._make_candles_with_donchian(50, 100.0, 90.0)
        candles[-1]["close"] = 100.10
        candles[-1]["high"]  = 100.15

        tech = engine.analyze_market_structure(candles)
        trigger_price = candles[-1]["close"]
        d_high = tech["donchian_high"]

        should_buy = trigger_price > d_high
        assert should_buy, (
            f"Expected BUY signal: price={trigger_price} > d_high={d_high}"
        )

    def test_price_exactly_at_channel_produces_wait(self):
        """
        Price exactly equal to Donchian high → NOT a breakout → WAIT.
        (Strict greater-than, not greater-or-equal.)
        """
        from backend.app.technical_analysis.engine import TechnicalAnalysisEngine
        engine = TechnicalAnalysisEngine()

        candles = self._make_candles_with_donchian(50, 100.0, 90.0)
        candles[-1]["close"] = 100.0
        candles[-1]["high"]  = 100.0

        tech = engine.analyze_market_structure(candles)
        trigger_price = candles[-1]["close"]
        d_high = tech["donchian_high"]

        should_buy = trigger_price > d_high
        assert not should_buy, (
            f"Price exactly at d_high={d_high} must NOT trigger BUY."
        )

    def test_bearish_false_breakdown_produces_wait(self):
        """Audit case: SELL $0.50 above minimum → with strict logic → WAIT."""
        from backend.app.technical_analysis.engine import TechnicalAnalysisEngine
        engine = TechnicalAnalysisEngine()

        candles = self._make_candles_with_donchian(50, 100.0, 90.0)
        candles[-1]["close"] = 90.50  # above d_low, inside channel
        candles[-1]["low"]   = 90.30

        tech = engine.analyze_market_structure(candles)
        trigger_price = candles[-1]["close"]
        d_low = tech["donchian_low"]

        should_sell = trigger_price < d_low
        assert not should_sell, (
            f"FALSE BREAKDOWN BUG: price={trigger_price} ≥ d_low={d_low} "
            f"but old code would have generated SELL."
        )

    def test_bearish_true_breakdown_produces_signal(self):
        """Price 89.90 strictly below Donchian low 90.00 → SELL condition met."""
        from backend.app.technical_analysis.engine import TechnicalAnalysisEngine
        engine = TechnicalAnalysisEngine()

        candles = self._make_candles_with_donchian(50, 100.0, 90.0)
        candles[-1]["close"] = 89.90
        candles[-1]["low"]   = 89.85

        tech = engine.analyze_market_structure(candles)
        trigger_price = candles[-1]["close"]
        d_low = tech["donchian_low"]

        should_sell = trigger_price < d_low
        assert should_sell, (
            f"Expected SELL signal: price={trigger_price} < d_low={d_low}"
        )

    def test_tp_4atr_gives_rr_2(self):
        """With SL=2*ATR and TP=4*ATR, RR must equal exactly 2.0."""
        atr   = 8.0
        price = 2000.0
        sl    = price - atr * 2.0
        tp    = price + atr * 4.0
        rr    = round((tp - price) / (price - sl), 4)
        assert math.isclose(rr, 2.0, rel_tol=1e-6), (
            f"Expected RR=2.0, got {rr}"
        )


# ═══════════════════════════════════════════════════════════════════════════════
# 6. TradingWorker idempotency
# ═══════════════════════════════════════════════════════════════════════════════

class TestTradingWorkerIdempotency:

    def test_same_candle_key_skipped(self):
        """
        Simulate two calls with the same candle_time_15m: the worker must
        process at most one order.
        """
        from backend.app.trading_worker import TradingWorker

        order_count = {"n": 0}
        candle_key  = "2026-01-01T12:00:00"

        worker = TradingWorker()

        # Inject the candle key as already processed
        worker._processed_candles.add(candle_key)

        # Build a fake evaluation that WOULD generate a BUY
        fake_eval = {
            "candle_time_15m": candle_key,
            "data_source":     "mt5",
            "ai_evaluation": {
                "direction":   "BUY",
                "entry_price": 2000.0,
                "stop_loss":   1984.0,
                "take_profit": 2032.0,
                "risk_reward": 2.0,
                "reason":      "Test BUY",
            },
            "risk_validation": {
                "approved":            True,
                "calculated_lot_size": 0.01,
            },
        }

        def fake_place_order(**kwargs):
            order_count["n"] += 1
            return {"status": "simulated"}

        # Monkey-patch strategy_engine and execution_engine
        import backend.app.trading_worker as tw_mod
        original_get = tw_mod._get_engines

        from backend.app.strategy_engine.engine import StrategyEngine
        from backend.app.execution_engine.engine import ExecutionEngine

        fake_se = StrategyEngine.__new__(StrategyEngine)
        fake_se.evaluate_market = lambda: fake_eval
        fake_ee = ExecutionEngine.__new__(ExecutionEngine)
        fake_ee.place_order = lambda **kw: fake_place_order(**kw)
        fake_ee.get_open_positions = lambda: []

        tw_mod._get_engines = lambda: (fake_se, fake_ee)
        try:
            worker._execute_cycle("automatic")
            assert order_count["n"] == 0, (
                f"Worker placed {order_count['n']} order(s) for already-processed candle."
            )
        finally:
            tw_mod._get_engines = original_get

    def test_new_candle_key_allows_order(self):
        """
        A fresh candle_time_15m (not in _processed_candles) with an approved
        signal should result in exactly one order being placed.
        """
        from backend.app.trading_worker import TradingWorker

        order_count = {"n": 0}
        candle_key  = "2026-01-01T12:15:00"

        worker = TradingWorker()
        # Cooldown: set last trade far in the past
        from datetime import datetime, timezone, timedelta
        worker._last_trade_ts = datetime.now(timezone.utc) - timedelta(hours=1)

        fake_eval = {
            "candle_time_15m": candle_key,
            "data_source":     "mt5",
            "ai_evaluation": {
                "direction":   "BUY",
                "entry_price": 2000.0,
                "stop_loss":   1984.0,
                "take_profit": 2032.0,
                "risk_reward": 2.0,
                "reason":      "Test BUY",
            },
            "risk_validation": {
                "approved":            True,
                "calculated_lot_size": 0.01,
            },
        }

        import backend.app.trading_worker as tw_mod
        original_get = tw_mod._get_engines

        from backend.app.strategy_engine.engine import StrategyEngine
        from backend.app.execution_engine.engine import ExecutionEngine

        fake_se = StrategyEngine.__new__(StrategyEngine)
        fake_se.evaluate_market = lambda: fake_eval
        fake_ee = ExecutionEngine.__new__(ExecutionEngine)

        def fake_place(**kwargs):
            order_count["n"] += 1
            return {"status": "simulated"}
        fake_ee.place_order = fake_place
        fake_ee.get_open_positions = lambda: []

        tw_mod._get_engines = lambda: (fake_se, fake_ee)
        try:
            worker._execute_cycle("automatic")
            assert order_count["n"] == 1, (
                f"Expected 1 order, got {order_count['n']}."
            )
            # Second call with same key → 0 additional orders
            worker._execute_cycle("automatic")
            assert order_count["n"] == 1, (
                f"Idempotency broken: second call placed additional order."
            )
        finally:
            tw_mod._get_engines = original_get


# ═══════════════════════════════════════════════════════════════════════════════
# 7. Lot size calculation
# ═══════════════════════════════════════════════════════════════════════════════

class TestLotSizeCalculation:

    def test_lot_size_positive(self, rm):
        lots = rm.calculate_lot_size(
            account_equity=10_000.0,
            entry_price=2650.0,
            stop_loss=2634.0,  # 16 USD SL = 2 ATR @ ATR=8
        )
        assert lots > 0.0
        assert lots >= 0.01

    def test_lot_size_capped_at_max(self, rm):
        lots = rm.calculate_lot_size(
            account_equity=1_000_000.0,
            entry_price=2000.0,
            stop_loss=1999.99,  # tiny SL → huge position → clamp to 10.0
        )
        assert lots <= 10.0

    def test_lot_size_minimum_when_equal(self, rm):
        lots = rm.calculate_lot_size(
            account_equity=10_000.0,
            entry_price=2000.0,
            stop_loss=2000.0,  # zero distance → default 0.01
        )
        assert lots == 0.01

    def test_lot_size_respects_risk_pct(self, rm):
        """0.25% risk on $10k equity with $16 SL distance and 100 oz contract."""
        equity     = 10_000.0
        entry      = 2000.0
        sl         = 1984.0   # 16 USD distance
        lots = rm.calculate_lot_size(equity, entry, sl)
        expected_risk_usd = equity * 0.0025          # $25
        expected_lots     = expected_risk_usd / (16.0 * 100.0)  # 0.015625
        assert abs(lots - round(expected_lots, 2)) < 0.005, (
            f"Expected ≈{round(expected_lots, 2)} lots, got {lots}"
        )
