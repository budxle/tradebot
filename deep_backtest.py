"""Reproducible robustness report for the bundled XAU/USD research snapshot.

The script deliberately does not use live data or route orders. It evaluates
the existing Donchian/Chandelier hypothesis under the conservative backtester,
then writes a JSON and Markdown report to ``reports/``.
"""
from __future__ import annotations

import json
import random
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.app.backtesting.engine import BacktestEngine


DATA_PATH = Path("data/gold_hourly_yahoo.json")
REPORT_DIR = Path("reports")
RANDOM_SEED = 20261127


def load_candles() -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Load valid OHLC rows and calculate source-quality diagnostics."""
    with DATA_PATH.open(encoding="utf-8") as file:
        source = json.load(file)["chart"]["result"][0]

    quote = source["indicators"]["quote"][0]
    raw_rows = list(zip(source["timestamp"], quote["open"], quote["high"], quote["low"], quote["close"]))
    candles: list[dict[str, Any]] = []
    timestamps: list[datetime] = []
    invalid_ohlc = 0

    for timestamp, open_, high, low, close in raw_rows:
        if None in (open_, high, low, close):
            continue
        open_f, high_f, low_f, close_f = map(float, (open_, high, low, close))
        if high_f < max(open_f, close_f) or low_f > min(open_f, close_f) or high_f < low_f or low_f <= 0:
            invalid_ohlc += 1
            continue
        dt = datetime.fromtimestamp(timestamp, timezone.utc)
        timestamps.append(dt)
        candles.append(
            {
                "time": dt.isoformat(),
                "open": round(open_f, 2),
                "high": round(high_f, 2),
                "low": round(low_f, 2),
                "close": round(close_f, 2),
            }
        )

    gaps_hours = [
        (current - previous).total_seconds() / 3600.0
        for previous, current in zip(timestamps, timestamps[1:])
    ]
    source_quality = {
        "raw_rows": len(raw_rows),
        "valid_candles": len(candles),
        "missing_ohlc_rows": len(raw_rows) - len(candles) - invalid_ohlc,
        "invalid_ohlc_rows": invalid_ohlc,
        "first_timestamp_utc": timestamps[0].isoformat(),
        "last_timestamp_utc": timestamps[-1].isoformat(),
        "duplicate_timestamps": sum(gap == 0 for gap in gaps_hours),
        "non_monotonic_timestamps": sum(gap < 0 for gap in gaps_hours),
        "gaps_over_one_hour": sum(gap > 1.0003 for gap in gaps_hours),
        "two_hour_gaps": sum(1.9 <= gap <= 2.1 for gap in gaps_hours),
        "gaps_over_24_hours": sum(gap > 24 for gap in gaps_hours),
        "max_gap_hours": round(max(gaps_hours), 2),
    }
    return candles, source_quality


def run_engine(candles: list[dict[str, Any]], **kwargs: Any) -> dict[str, Any]:
    return BacktestEngine(**kwargs).run_backtest(candles, include_all_trades=True)


def backtest_periods(candles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    periods = [
        ("2024 H2", "2024-07-01", "2025-01-01"),
        ("2025 H1", "2025-01-01", "2025-07-01"),
        ("2025 H2", "2025-07-01", "2026-01-01"),
        ("2026 YTD", "2026-01-01", "2027-01-01"),
    ]
    results = []
    for name, start, end in periods:
        subset = [candle for candle in candles if start <= candle["time"][:10] < end]
        result = run_engine(subset)
        trades = result.pop("all_trades", [])
        results.append(
            {
                "period": name,
                "candles": len(subset),
                "trades": result.get("total_trades", 0),
                "profit_factor": result.get("profit_factor"),
                "return_pct": result.get("return_pct"),
                "max_drawdown_pct": result.get("max_drawdown_pct"),
                "win_rate": result.get("win_rate"),
                "buy_profit_factor": attribution(trades)["by_direction"]["BUY"]["profit_factor"],
                "sell_profit_factor": attribution(trades)["by_direction"]["SELL"]["profit_factor"],
            }
        )
    return results


def cost_stress(candles: list[dict[str, Any]]) -> list[dict[str, Any]]:
    scenarios = [
        ("base", {"spread_pips": 0.30, "slippage_price": 0.05, "commission_per_lot": 7.0}),
        ("stressed", {"spread_pips": 0.60, "slippage_price": 0.15, "commission_per_lot": 14.0}),
        ("severe", {"spread_pips": 1.00, "slippage_price": 0.25, "commission_per_lot": 20.0}),
    ]
    results = []
    for name, config in scenarios:
        result = run_engine(candles, **config)
        results.append(
            {
                "scenario": name,
                **config,
                "trades": result["total_trades"],
                "profit_factor": result["profit_factor"],
                "return_pct": result["return_pct"],
                "max_drawdown_pct": result["max_drawdown_pct"],
            }
        )
    return results


def quantile(values: list[float], percentile: float) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    index = (len(ordered) - 1) * percentile
    lower, upper = int(index), min(int(index) + 1, len(ordered) - 1)
    return ordered[lower] + (ordered[upper] - ordered[lower]) * (index - lower)


def block_bootstrap(trades: list[dict[str, Any]], paths: int = 5_000, block_size: int = 5) -> dict[str, Any]:
    """Block-bootstrap historical trade returns to retain short loss clusters."""
    returns = [trade["return_pct"] / 100.0 for trade in trades]
    if len(returns) < block_size:
        return {"error": "Insufficient closed trades for bootstrap."}

    rng = random.Random(RANDOM_SEED)
    ending_equity: list[float] = []
    max_drawdowns: list[float] = []
    count = len(returns)

    for _ in range(paths):
        sampled: list[float] = []
        while len(sampled) < count:
            start = rng.randrange(count)
            sampled.extend(returns[(start + offset) % count] for offset in range(block_size))
        sampled = sampled[:count]

        equity = peak = 1.0
        max_dd = 0.0
        for trade_return in sampled:
            equity *= 1.0 + trade_return
            peak = max(peak, equity)
            max_dd = max(max_dd, (peak - equity) / peak * 100.0)
        ending_equity.append(equity)
        max_drawdowns.append(max_dd)

    return {
        "paths": paths,
        "block_size_trades": block_size,
        "seed": RANDOM_SEED,
        "probability_of_loss_pct": round(sum(value < 1.0 for value in ending_equity) / paths * 100.0, 2),
        "ending_return_p05_pct": round((quantile(ending_equity, 0.05) - 1.0) * 100.0, 2),
        "ending_return_median_pct": round((quantile(ending_equity, 0.50) - 1.0) * 100.0, 2),
        "ending_return_p95_pct": round((quantile(ending_equity, 0.95) - 1.0) * 100.0, 2),
        "max_drawdown_median_pct": round(quantile(max_drawdowns, 0.50), 2),
        "max_drawdown_p95_pct": round(quantile(max_drawdowns, 0.95), 2),
    }


def trade_statistics(trades: list[dict[str, Any]]) -> dict[str, Any]:
    returns = [trade["return_pct"] for trade in trades]
    pnls = [trade["pnl"] for trade in trades]
    std = statistics.stdev(returns) if len(returns) > 1 else 0.0
    mean = statistics.mean(returns) if returns else 0.0
    return {
        "closed_trades": len(trades),
        "expectancy_usd_per_trade": round(statistics.mean(pnls), 2) if pnls else 0.0,
        "mean_return_pct_per_trade": round(mean, 4),
        "median_return_pct_per_trade": round(statistics.median(returns), 4) if returns else 0.0,
        "return_stddev_pct": round(std, 4),
        "naive_trade_t_stat": round(mean / (std / len(returns) ** 0.5), 3) if std else 0.0,
        "note": "The t-stat assumes independent trades and is descriptive only; block bootstrap is preferred here.",
    }


def summarize_trades(trades: list[dict[str, Any]]) -> dict[str, Any]:
    """Descriptive subgroup metrics; not a parameter-selection mechanism."""
    winners = [trade for trade in trades if trade["pnl"] > 0]
    losers = [trade for trade in trades if trade["pnl"] <= 0]
    gross_profit = sum(trade["pnl"] for trade in winners)
    gross_loss = abs(sum(trade["pnl"] for trade in losers))
    return {
        "trades": len(trades),
        "win_rate_pct": round(len(winners) / len(trades) * 100.0, 2) if trades else 0.0,
        "profit_factor": round(gross_profit / gross_loss, 2) if gross_loss else None,
        "expectancy_usd": round(statistics.mean([trade["pnl"] for trade in trades]), 2) if trades else 0.0,
    }


def attribution(trades: list[dict[str, Any]]) -> dict[str, Any]:
    direction = {
        side: summarize_trades([trade for trade in trades if trade["type"] == side])
        for side in ("BUY", "SELL")
    }
    exits = {
        reason: summarize_trades([trade for trade in trades if trade["exit_reason"] == reason])
        for reason in sorted({trade["exit_reason"] for trade in trades})
    }

    buckets = {
        "London_07_12_UTC": range(7, 13),
        "NY_overlap_13_16_UTC": range(13, 17),
        "NY_afternoon_17_20_UTC": range(17, 21),
    }
    by_session = {}
    for name, hours in buckets.items():
        selected = []
        for trade in trades:
            entry_time = datetime.fromisoformat(trade["entry_time"])
            if entry_time.hour in hours:
                selected.append(trade)
        by_session[name] = summarize_trades(selected)

    return {"by_direction": direction, "by_exit_reason": exits, "by_entry_session": by_session}


def render_report(report: dict[str, Any]) -> str:
    baseline = report["baseline"]
    quality = report["data_quality"]
    lines = [
        "# XAU/USD deep backtest report",
        "",
        "## Scope and decision",
        "",
        "This is a historical research result, not a trading signal or a deployment approval. "
        "The strategy is rejected for automated use unless it later passes independent out-of-sample validation.",
        "",
        "## Dataset quality",
        "",
        f"- Coverage: {quality['first_timestamp_utc']} to {quality['last_timestamp_utc']}",
        f"- Valid OHLC candles: {quality['valid_candles']:,}; missing OHLC rows: {quality['missing_ohlc_rows']:,}; invalid OHLC rows: {quality['invalid_ohlc_rows']:,}.",
        f"- Gaps >1h: {quality['gaps_over_one_hour']:,} (2h: {quality['two_hour_gaps']:,}; >24h: {quality['gaps_over_24_hours']:,}; max: {quality['max_gap_hours']}h).",
        "- Consequence: this Yahoo snapshot is acceptable for hypothesis screening, not for broker-grade execution validation.",
        "",
        "## Whole-sample conservative result",
        "",
        f"- Trades: {baseline['total_trades']}; return: {baseline['return_pct']}%; PF: {baseline['profit_factor']}; max DD: {baseline['max_drawdown_pct']}%; win rate: {baseline['win_rate']}%.",
        f"- Per-trade Sharpe: {baseline['sharpe_ratio']}; expectancy: ${report['trade_statistics']['expectancy_usd_per_trade']}; naive t-stat: {report['trade_statistics']['naive_trade_t_stat']}.",
        "- Model: next-bar-open entry, bid/ask spread, adverse slippage, commission, and no same-bar trailing-stop hindsight.",
        "",
        "## Calendar robustness",
        "",
        "| Period | Candles | Trades | PF | Return | Max DD |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in report["periods"]:
        lines.append(
            f"| {row['period']} | {row['candles']} | {row['trades']} | {row['profit_factor']} | {row['return_pct']}% | {row['max_drawdown_pct']}% |"
        )

    lines.extend([
        "",
        "### Directional stability by period (exploratory)",
        "",
        "| Period | Buy PF | Sell PF |",
        "| --- | ---: | ---: |",
    ])
    for row in report["periods"]:
        lines.append(
            f"| {row['period']} | {row['buy_profit_factor'] if row['buy_profit_factor'] is not None else 'n/a'} | {row['sell_profit_factor'] if row['sell_profit_factor'] is not None else 'n/a'} |"
        )

    lines.extend(["", "## Cost stress", "", "| Scenario | PF | Return | Max DD |", "| --- | ---: | ---: | ---: |"])
    for row in report["cost_stress"]:
        lines.append(
            f"| {row['scenario']} | {row['profit_factor']} | {row['return_pct']}% | {row['max_drawdown_pct']}% |"
        )

    bootstrap = report["block_bootstrap"]
    lines.extend(
        [
            "",
            "## Block-bootstrap Monte Carlo",
            "",
            f"- {bootstrap['paths']:,} paths, {bootstrap['block_size_trades']}-trade blocks, fixed seed {bootstrap['seed']}.",
            f"- Probability of loss: {bootstrap['probability_of_loss_pct']}%; terminal return P5/median/P95: {bootstrap['ending_return_p05_pct']}% / {bootstrap['ending_return_median_pct']}% / {bootstrap['ending_return_p95_pct']}%.",
            f"- Maximum drawdown median/P95: {bootstrap['max_drawdown_median_pct']}% / {bootstrap['max_drawdown_p95_pct']}%.",
            "",
            "## Interpretation",
            "",
            "If one calendar segment is materially negative, costs erase the result, or P95 drawdown exceeds the predeclared risk budget, the correct outcome is `NO DEPLOY`, not parameter tuning. The current report is designed to falsify, not market, the strategy.",
        ]
    )

    lines.extend(
        [
            "",
            "## Exploratory attribution (not a rule-selection result)",
            "",
            "| Group | Trades | Win rate | PF | Expectancy |",
            "| --- | ---: | ---: | ---: | ---: |",
        ]
    )
    for section, groups in report["attribution"].items():
        for name, metrics in groups.items():
            profit_factor = metrics["profit_factor"] if metrics["profit_factor"] is not None else "n/a"
            lines.append(
                f"| {section}: {name} | {metrics['trades']} | {metrics['win_rate_pct']}% | {profit_factor} | ${metrics['expectancy_usd']} |"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    candles, data_quality = load_candles()
    baseline = run_engine(candles)
    trades = baseline.pop("all_trades", [])
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_quality": data_quality,
        "baseline": baseline,
        "periods": backtest_periods(candles),
        "cost_stress": cost_stress(candles),
        "trade_statistics": trade_statistics(trades),
        "block_bootstrap": block_bootstrap(trades),
        "attribution": attribution(trades),
    }

    REPORT_DIR.mkdir(exist_ok=True)
    (REPORT_DIR / "xauusd_deep_backtest_metrics.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    (REPORT_DIR / "xauusd_deep_backtest_report.md").write_text(
        render_report(report), encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
