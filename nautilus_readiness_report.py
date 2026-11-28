"""Record why the local Yahoo snapshot cannot yet enter a Nautilus replay."""
from __future__ import annotations

import json
from pathlib import Path

from backend.app.research.nautilus_readiness import assess_replay_readiness


REPORT_DIR = Path("reports")


def main() -> None:
    # The local source contains timestamp plus mid-price OHLC only.  Supplying
    # exactly those fields makes the absence of executable bid/ask evidence
    # visible rather than silently synthesising it.
    readiness = assess_replay_readiness(
        quote_fields={"timestamp_utc", "open", "high", "low", "close"},
        instrument_fields=set(),
    )
    payload = readiness.as_dict()
    REPORT_DIR.mkdir(exist_ok=True)
    (REPORT_DIR / "xauusd_nautilus_readiness.json").write_text(
        json.dumps(payload, indent=2), encoding="utf-8"
    )
    markdown = "# NautilusTrader XAU/USD replay readiness\n\n"
    markdown += f"**Status: `{payload['status']}`**\n\n"
    markdown += "This is an offline-simulation readiness check, never a live-trading permission.\n\n"
    markdown += f"- Installed NautilusTrader version: `{payload['nautilus_version'] or 'not installed'}`\n"
    markdown += f"- Missing bid/ask fields: {', '.join(payload['missing_quote_fields']) or 'none'}\n"
    markdown += f"- Missing contract fields: {', '.join(payload['missing_instrument_fields']) or 'none'}\n"
    markdown += "\n## Blockers\n\n" + "\n".join(f"- {reason}" for reason in payload["reasons"]) + "\n"
    (REPORT_DIR / "xauusd_nautilus_readiness.md").write_text(markdown, encoding="utf-8")
    print(json.dumps(payload, indent=2))


if __name__ == "__main__":
    main()
