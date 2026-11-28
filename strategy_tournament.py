"""Pre-registered, small strategy tournament for XAU/USD research.

This script is deliberately not an optimiser.  It compares three hypotheses
chosen before looking at their results, reserves 2026 as a chronological
holdout, and never promotes a strategy merely because its full-sample result
looks good.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.backtesting.engine import BacktestEngine
from deep_backtest import load_candles


REPORT_DIR = Path("reports")
HOLDOUT_START = "2026-01-01"

# These specifications are fixed before this script is run.  They represent a
# legacy intraday breakout and two lower-turnover trend hypotheses, not a grid
# search over historical winners.
CANDIDATES = [
    {
        "name": "H1_legacy_breakout",
        "timeframe_hours": 1,
        "config": {
            "restrict_entry_sessions": True,
            "ema_fast_period": 50,
            "ema_slow_period": 200,
            "donchian_period": 20,
            "initial_stop_atr": 2.0,
            "trailing_stop_atr": 2.2,
            "take_profit_atr": 8.0,
        },
    },
    {
        "name": "H4_medium_term_trend",
        "timeframe_hours": 4,
        "config": {
            "restrict_entry_sessions": False,
            "ema_fast_period": 50,
            "ema_slow_period": 200,
            "donchian_period": 55,
            "initial_stop_atr": 2.0,
            "trailing_stop_atr": 3.0,
            "take_profit_atr": None,
        },
    },
    {
        "name": "D1_long_term_trend",
        "timeframe_hours": 24,
        "config": {
            "restrict_entry_sessions": False,
            "ema_fast_period": 50,
            "ema_slow_period": 200,
            "donchian_period": 55,
            "initial_stop_atr": 2.0,
            "trailing_stop_atr": 3.0,
            "take_profit_atr": None,
        },
    },
]


def resample(candles: list[dict[str, Any]], timeframe_hours: int) -> list[dict[str, Any]]:
    """Aggregate already ordered hourly candles without inventing missing bars."""
    if timeframe_hours == 1:
        return candles
    grouped: dict[datetime, list[dict[str, Any]]] = {}
    for candle in candles:
        timestamp = datetime.fromisoformat(candle["time"]).astimezone(timezone.utc)
        bucket_hour = timestamp.hour - (timestamp.hour % timeframe_hours)
        bucket = timestamp.replace(hour=bucket_hour, minute=0, second=0, microsecond=0)
        grouped.setdefault(bucket, []).append(candle)

    result = []
    for bucket, group in sorted(grouped.items()):
        result.append(
            {
                "time": bucket.isoformat(),
                "open": group[0]["open"],
                "high": max(candle["high"] for candle in group),
                "low": min(candle["low"] for candle in group),
                "close": group[-1]["close"],
            }
        )
    return result


def metrics(candles: list[dict[str, Any]], config: dict[str, Any], stressed: bool = False) -> dict[str, Any]:
    costs = {
        "spread_pips": 0.60 if stressed else 0.30,
        "slippage_price": 0.15 if stressed else 0.05,
        "commission_per_lot": 14.0 if stressed else 7.0,
    }
    result = BacktestEngine(**costs, **config).run_backtest(candles)
    if "error" in result:
        return {"error": result["error"]}
    return {
        "trades": result["total_trades"],
        "profit_factor": result["profit_factor"],
        "return_pct": result["return_pct"],
        "max_drawdown_pct": result["max_drawdown_pct"],
        "sharpe_ratio": result["sharpe_ratio"],
    }


def passes_holdout_gate(base: dict[str, Any], stressed: dict[str, Any]) -> tuple[bool, list[str]]:
    """Predeclared minimum evidence gate, not an investment recommendation."""
    reasons = []
    if "error" in base:
        return False, [base["error"]]
    if base["trades"] < 30:
        reasons.append("fewer than 30 holdout trades")
    if base["profit_factor"] < 1.15 or base["return_pct"] <= 0:
        reasons.append("base holdout has insufficient net profitability")
    if base["max_drawdown_pct"] > 10.0:
        reasons.append("base holdout drawdown exceeds 10%")
    if "error" in stressed or stressed["profit_factor"] <= 1.0:
        reasons.append("edge does not survive stressed execution costs")
    return not reasons, reasons


def render(rows: list[dict[str, Any]]) -> str:
    lines = [
        "# XAU/USD strategy tournament",
        "",
        "## Protocol",
        "",
        "Candidates and acceptance criteria were fixed before the run. The 2026 segment is a chronological holdout, not a source of parameters. A candidate needs at least 30 holdout trades, positive return, PF ≥ 1.15, max drawdown ≤ 10%, and PF > 1.0 under stressed costs. Passing this screen would still not be proof of tradability.",
        "",
        "| Candidate | Timeframe | Holdout trades | Base PF | Base return | Base DD | Stressed PF | Verdict |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |",
    ]
    for row in rows:
        base, stressed = row["holdout_base"], row["holdout_stressed"]
        if "error" in base:
            lines.append(f"| {row['name']} | {row['timeframe']} | n/a | n/a | n/a | n/a | n/a | REJECTED: {base['error']} |")
        else:
            verdict = "PASS_SCREEN" if row["passes_holdout_gate"] else "REJECTED: " + "; ".join(row["reasons"])
            lines.append(
                f"| {row['name']} | {row['timeframe']} | {base['trades']} | {base['profit_factor']} | {base['return_pct']}% | {base['max_drawdown_pct']}% | {stressed.get('profit_factor', 'n/a')} | {verdict} |"
            )
    lines.extend(
        [
            "",
            "## Interpretation",
            "",
            "No candidate should be deployed from this screening alone. The local Yahoo snapshot has material missing data and is too short for a credible gold-trend claim. Any `PASS_SCREEN` result would require confirmation on independent, broker-quality bid/ask data and an untouched final holdout.",
        ]
    )
    return "\n".join(lines) + "\n"


def main() -> None:
    hourly, quality = load_candles()
    rows = []
    for candidate in CANDIDATES:
        bars = resample(hourly, candidate["timeframe_hours"])
        development = [bar for bar in bars if bar["time"][:10] < HOLDOUT_START]
        holdout = [bar for bar in bars if bar["time"][:10] >= HOLDOUT_START]
        holdout_base = metrics(holdout, candidate["config"])
        holdout_stressed = metrics(holdout, candidate["config"], stressed=True)
        passed, reasons = passes_holdout_gate(holdout_base, holdout_stressed)
        rows.append(
            {
                "name": candidate["name"],
                "timeframe": f"{candidate['timeframe_hours']}H",
                "config": candidate["config"],
                "development": metrics(development, candidate["config"]),
                "holdout_base": holdout_base,
                "holdout_stressed": holdout_stressed,
                "passes_holdout_gate": passed,
                "reasons": reasons,
            }
        )

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "holdout_start": HOLDOUT_START,
        "data_quality": quality,
        "candidates": rows,
    }
    REPORT_DIR.mkdir(exist_ok=True)
    (REPORT_DIR / "xauusd_strategy_tournament.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (REPORT_DIR / "xauusd_strategy_tournament.md").write_text(render(rows), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
