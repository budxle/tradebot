"""Fail-closed gate for promoting XAU/USD research hypotheses.

The gate is deliberately independent from signal generation and order routing.
Its job is to make a promotion decision from precomputed research evidence; it
does not predict prices or claim that a passing candidate will be profitable.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Mapping


@dataclass(frozen=True)
class ValidationThresholds:
    """Minimum evidence needed before a candidate can leave research mode."""

    minimum_years: float = 5.0
    maximum_missing_ohlc_ratio: float = 0.005
    minimum_closed_trades: int = 200
    minimum_profit_factor: float = 1.15
    maximum_max_drawdown_pct: float = 10.0
    maximum_bootstrap_loss_probability_pct: float = 20.0
    maximum_bootstrap_p95_drawdown_pct: float = 15.0
    minimum_walk_forward_folds: int = 3
    minimum_walk_forward_pass_ratio: float = 0.80


@dataclass(frozen=True)
class GateDecision:
    status: str
    reasons: tuple[str, ...]

    @property
    def eligible_for_execution_research(self) -> bool:
        """True only for a fully evidenced candidate; never an order permission."""
        return self.status == "RESEARCH_CANDIDATE"


def _coverage_years(data_quality: Mapping[str, Any]) -> float:
    try:
        first = datetime.fromisoformat(str(data_quality["first_timestamp_utc"]))
        last = datetime.fromisoformat(str(data_quality["last_timestamp_utc"]))
    except (KeyError, TypeError, ValueError):
        return 0.0
    return max(0.0, (last - first).total_seconds() / (365.25 * 24 * 60 * 60))


def assess_research_report(
    report: Mapping[str, Any], thresholds: ValidationThresholds = ValidationThresholds()
) -> GateDecision:
    """Apply data, out-of-sample, cost and tail-risk gates.

    The input shape is the JSON produced by ``deep_backtest.py``. Missing
    evidence is a rejection rather than an assumption of safety.
    """
    reasons: list[str] = []
    data = report.get("data_quality", {})
    raw_rows = float(data.get("raw_rows", 0) or 0)
    missing_rows = float(data.get("missing_ohlc_rows", raw_rows) or 0)
    missing_ratio = missing_rows / raw_rows if raw_rows else 1.0
    years = _coverage_years(data)

    if years < thresholds.minimum_years:
        reasons.append(
            f"data coverage {years:.2f}y is below the {thresholds.minimum_years:.1f}y minimum"
        )
    if missing_ratio > thresholds.maximum_missing_ohlc_ratio:
        reasons.append(
            f"missing OHLC ratio {missing_ratio:.1%} exceeds {thresholds.maximum_missing_ohlc_ratio:.1%}"
        )

    baseline = report.get("baseline", {})
    if int(baseline.get("total_trades", 0) or 0) < thresholds.minimum_closed_trades:
        reasons.append("insufficient closed trades")
    if float(baseline.get("profit_factor", 0) or 0) < thresholds.minimum_profit_factor:
        reasons.append("baseline profit factor below threshold")
    max_drawdown = baseline.get("max_drawdown_pct")
    if max_drawdown is None or float(max_drawdown) > thresholds.maximum_max_drawdown_pct:
        reasons.append("baseline maximum drawdown exceeds threshold")

    periods = report.get("periods", [])
    if not periods or any(float(period.get("profit_factor", 0) or 0) <= 1.0 for period in periods):
        reasons.append("not every chronological period is net-profitable after costs")

    stress = {row.get("scenario"): row for row in report.get("cost_stress", [])}
    stressed = stress.get("stressed")
    if not stressed or float(stressed.get("profit_factor", 0) or 0) <= 1.0:
        reasons.append("edge does not survive the predeclared stressed-cost scenario")

    bootstrap = report.get("block_bootstrap", {})
    if float(bootstrap.get("probability_of_loss_pct", 100) or 100) > thresholds.maximum_bootstrap_loss_probability_pct:
        reasons.append("bootstrap probability of loss exceeds threshold")
    if float(bootstrap.get("max_drawdown_p95_pct", float("inf")) or float("inf")) > thresholds.maximum_bootstrap_p95_drawdown_pct:
        reasons.append("bootstrap 95th-percentile drawdown exceeds threshold")

    walk_forward = report.get("walk_forward", {}).get("summary", {})
    fold_count = int(walk_forward.get("fold_count", 0) or 0)
    base_pass_ratio = float(walk_forward.get("base_pass_ratio", 0) or 0)
    stressed_pass_ratio = float(walk_forward.get("stressed_pass_ratio", 0) or 0)
    if fold_count < thresholds.minimum_walk_forward_folds:
        reasons.append("insufficient purged chronological walk-forward folds")
    if base_pass_ratio < thresholds.minimum_walk_forward_pass_ratio:
        reasons.append("walk-forward base-cost stability is below threshold")
    if stressed_pass_ratio < thresholds.minimum_walk_forward_pass_ratio:
        reasons.append("walk-forward stressed-cost stability is below threshold")

    return GateDecision(
        status="NO_GO" if reasons else "RESEARCH_CANDIDATE",
        reasons=tuple(reasons),
    )
