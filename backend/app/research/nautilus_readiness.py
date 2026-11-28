"""Fail-closed prerequisites for an offline NautilusTrader XAU/USD replay.

NautilusTrader is valuable for event-driven simulation, but converting delayed
mid-price OHLC into bid/ask events would manufacture execution evidence.  This
module states the data contract and deliberately blocks an adapter until the
contract is met.  It never opens a broker connection or submits an order.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from importlib import metadata
from typing import Iterable, Mapping


REQUIRED_QUOTE_FIELDS = frozenset(
    {
        "timestamp_utc",
        "bid_open",
        "bid_high",
        "bid_low",
        "bid_close",
        "ask_open",
        "ask_high",
        "ask_low",
        "ask_close",
    }
)
REQUIRED_INSTRUMENT_FIELDS = frozenset(
    {
        "symbol",
        "quote_currency",
        "price_increment",
        "size_increment",
        "lot_size",
        "trading_hours_utc",
    }
)


@dataclass(frozen=True)
class ReplayReadiness:
    """A research infrastructure result, never trading permission."""

    status: str
    nautilus_version: str | None
    missing_quote_fields: tuple[str, ...]
    missing_instrument_fields: tuple[str, ...]
    reasons: tuple[str, ...]

    def as_dict(self) -> dict[str, object]:
        return asdict(self)


def installed_nautilus_version() -> str | None:
    """Return the locally installed package version without requiring an adapter."""
    try:
        return metadata.version("nautilus_trader")
    except metadata.PackageNotFoundError:
        return None


def assess_replay_readiness(
    quote_fields: Iterable[str],
    instrument_fields: Iterable[str],
    *,
    nautilus_version: str | None = None,
) -> ReplayReadiness:
    """Check whether a broker-quality data replay *may* be implemented offline.

    Passing produces ``READY_FOR_OFFLINE_ADAPTER`` only. A concrete adapter
    still requires recorded broker data, replay-equivalence tests and a
    separate review; no status in this module permits live execution.
    """
    version = nautilus_version if nautilus_version is not None else installed_nautilus_version()
    quote_set = {str(field) for field in quote_fields}
    instrument_set = {str(field) for field in instrument_fields}
    missing_quotes = tuple(sorted(REQUIRED_QUOTE_FIELDS - quote_set))
    missing_instrument = tuple(sorted(REQUIRED_INSTRUMENT_FIELDS - instrument_set))
    reasons: list[str] = []
    if version is None:
        reasons.append("nautilus_trader is not installed in this research environment")
    if missing_quotes:
        reasons.append("broker bid/ask OHLC replay data is incomplete")
    if missing_instrument:
        reasons.append("broker XAUUSD contract metadata is incomplete")
    return ReplayReadiness(
        status="BLOCKED" if reasons else "READY_FOR_OFFLINE_ADAPTER",
        nautilus_version=version,
        missing_quote_fields=missing_quotes,
        missing_instrument_fields=missing_instrument,
        reasons=tuple(reasons),
    )
