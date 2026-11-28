"""Regression tests for the anti-look-ahead backtest contract."""
from datetime import datetime, timedelta, timezone

from backend.app.backtesting.engine import BacktestEngine
from backend.app.execution_engine.engine import ExecutionEngine

START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _breakout_then_intrabar_stop() -> list[dict]:
    """Create an EMA-uptrend, then a breakout whose next bar hits its stop."""
    candles = []
    for index in range(202):
        close = 100.0 + index * 0.02
        candles.append(
            {
                "time": (START + timedelta(hours=index)).isoformat(),
                "open": close,
                "high": close + 0.10,
                "low": close - 0.10,
                "close": close,
            }
        )

    # At t=200, this is strictly above the preceding Donchian high.
    candles[200].update({"open": 104.0, "high": 106.10, "low": 103.80, "close": 106.0})
    # The actual next-bar fill is followed by an adverse intrabar low.
    candles[201].update({"open": 107.0, "high": 107.10, "low": 100.0, "close": 106.0})
    return candles


def test_backtest_fills_next_bar_and_honours_intrabar_stop():
    result = BacktestEngine(slippage_price=0.05).run_backtest(
        _breakout_then_intrabar_stop()
    )

    assert result["total_trades"] == 1
    trade = result["trades"][0]
    assert trade["entry_time"] == (START + timedelta(hours=201)).isoformat()
    assert trade["exit_reason"] == "protective_stop"
    assert trade["pnl"] < 0
    assert result["execution_assumptions"]["fill"] == "next_bar_open"


def test_execution_is_disabled_without_explicit_environment_opt_in(monkeypatch):
    monkeypatch.delenv("GOLDTRADER_ENABLE_BROKER_EXECUTION", raising=False)
    result = ExecutionEngine().place_order("BUY", 0.01, 1900.0, 2100.0)
    assert result["status"] == "blocked"
