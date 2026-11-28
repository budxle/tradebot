from backend.app.research.validation_gate import assess_research_report


def _report() -> dict:
    return {
        "data_quality": {
            "raw_rows": 10_000,
            "missing_ohlc_rows": 0,
            "first_timestamp_utc": "2018-01-01T00:00:00+00:00",
            "last_timestamp_utc": "2024-01-02T00:00:00+00:00",
        },
        "baseline": {
            "total_trades": 250,
            "profit_factor": 1.3,
            "max_drawdown_pct": 8.0,
        },
        "periods": [{"profit_factor": 1.1}, {"profit_factor": 1.2}],
        "cost_stress": [{"scenario": "stressed", "profit_factor": 1.05}],
        "block_bootstrap": {
            "probability_of_loss_pct": 15.0,
            "max_drawdown_p95_pct": 12.0,
        },
        "walk_forward": {
            "summary": {
                "fold_count": 4,
                "base_pass_ratio": 1.0,
                "stressed_pass_ratio": 1.0,
            }
        },
    }


def test_gate_promotes_only_complete_evidence():
    decision = assess_research_report(_report())
    assert decision.status == "RESEARCH_CANDIDATE"
    assert decision.eligible_for_execution_research


def test_gate_fails_closed_when_evidence_is_insufficient():
    report = _report()
    report["baseline"]["profit_factor"] = 0.99
    report["data_quality"]["missing_ohlc_rows"] = 400
    decision = assess_research_report(report)
    assert decision.status == "NO_GO"
    assert not decision.eligible_for_execution_research
    assert len(decision.reasons) >= 2
