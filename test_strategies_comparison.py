"""Run the single source of truth backtest on the bundled research snapshot.

Despite its historical filename, this is not a pytest test and it does not make
any profitability claim. Use it to inspect in-sample diagnostics only.
"""
import json
from datetime import datetime

from backend.app.backtesting.engine import BacktestEngine


def load_candles() -> list[dict]:
    with open("data/gold_hourly_yahoo.json", encoding="utf-8") as file:
        data = json.load(file)

    result = data["chart"]["result"][0]
    quote = result["indicators"]["quote"][0]
    candles = []
    for timestamp, open_, high, low, close in zip(
        result["timestamp"], quote["open"], quote["high"], quote["low"], quote["close"]
    ):
        if None not in (open_, high, low, close):
            candles.append(
                {
                    "time": datetime.fromtimestamp(timestamp).isoformat(),
                    "open": round(float(open_), 2),
                    "high": round(float(high), 2),
                    "low": round(float(low), 2),
                    "close": round(float(close), 2),
                }
            )
    return candles


def run_research_backtest() -> None:
    result = BacktestEngine().run_backtest(load_candles())
    print("=== DONCHIAN / CHANDELIER — IN-SAMPLE RESEARCH ONLY ===")
    for key in (
        "validation_status",
        "total_trades",
        "win_rate",
        "profit_factor",
        "return_pct",
        "max_drawdown_pct",
        "sharpe_ratio",
    ):
        print(f"{key}: {result.get(key)}")
    print(f"execution_assumptions: {result.get('execution_assumptions')}")


if __name__ == "__main__":
    run_research_backtest()
