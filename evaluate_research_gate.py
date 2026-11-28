"""Evaluate the research gate against the latest reproducible XAU/USD report."""
from __future__ import annotations

import json
from pathlib import Path

from backend.app.research.validation_gate import assess_research_report


REPORT_DIR = Path("reports")


def main() -> None:
    source_path = REPORT_DIR / "xauusd_deep_backtest_metrics.json"
    report = json.loads(source_path.read_text(encoding="utf-8"))
    walk_forward_path = REPORT_DIR / "xauusd_skfolio_walkforward.json"
    if walk_forward_path.exists():
        report["walk_forward"] = json.loads(walk_forward_path.read_text(encoding="utf-8"))
    decision = assess_research_report(report)
    output = {"status": decision.status, "reasons": list(decision.reasons)}
    (REPORT_DIR / "xauusd_research_gate.json").write_text(
        json.dumps(output, indent=2), encoding="utf-8"
    )
    markdown = "# XAU/USD research gate\n\n"
    markdown += f"**Decision: `{decision.status}`**\n\n"
    markdown += "\n".join(f"- {reason}" for reason in decision.reasons) + "\n"
    (REPORT_DIR / "xauusd_research_gate.md").write_text(markdown, encoding="utf-8")
    print(json.dumps(output, indent=2))


if __name__ == "__main__":
    main()
