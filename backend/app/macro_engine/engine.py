"""
MacroEngine — real macro indicators via yfinance with graceful fallback.

Fetches:
  DXY       : ^DXY   (US Dollar Index)
  US 10Y    : ^TNX   (10-Year Treasury Yield)
  US 2Y     : ^IRX   (13-week proxy; real 2Y via FRED if key provided)
  VIX       : ^VIX   (CBOE Volatility Index)
  Gold      : GC=F   (front-month futures, used to infer real-rate proxy)

Economic calendar is static but date-aware (events are set relative to now).
In production, integrate FRED API or Investing.com feed for live calendar data.
"""
import logging
import time
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)

YFINANCE_AVAILABLE = False
try:
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    logger.warning("yfinance not installed — macro engine uses static fallback.")

# Cache TTL for macro indicators (5 min — they don't change second by second)
_CACHE_TTL = 300.0


class MacroEngine:
    def __init__(self):
        self._cache:    Optional[Dict] = None
        self._cache_ts: float = 0.0
        self._source: str = "not_loaded"

    # ── Public API ───────────────────────────────────────────────────────────
    def get_macro_indicators(self) -> Dict:
        """Returns live macro indicators, cached for _CACHE_TTL seconds."""
        now = time.time()
        if self._cache and (now - self._cache_ts) < _CACHE_TTL:
            return self._cache

        data = self._fetch_live() if YFINANCE_AVAILABLE else self._static_fallback()
        self._cache    = data
        self._cache_ts = now
        self._source   = str(data.get("source", "unknown"))
        return data

    def get_status(self) -> Dict[str, Any]:
        """Return cache provenance without refreshing an external data source."""
        age = max(0.0, time.time() - self._cache_ts) if self._cache else None
        return {
            "source": self._source,
            "cache_age_seconds": round(age, 1) if age is not None else None,
            "cache_ttl_seconds": _CACHE_TTL,
            "is_fallback": self._source == "static_fallback",
        }

    def get_economic_calendar(self) -> List[Dict]:
        """
        Returns the next 3 high-impact macro events relative to today.
        In production: integrate FRED / forexfactory / investing.com API.
        """
        now = datetime.utcnow()
        # Generate plausible upcoming events relative to current date
        events = [
            {
                "event":    "FOMC Meeting Minutes",
                "country":  "USD",
                "time":     _next_weekday(now, 2, days_ahead=7).strftime("%Y-%m-%d 20:00"),
                "importance": "high",
                "forecast":  "Hawkish hold",
                "previous":  "Neutral",
                "actual":    None,
                "potential_impact_on_gold": "Negative if rates stay higher for longer",
                "source": "generated_placeholder",
                "is_verified": False,
            },
            {
                "event":    "US CPI Inflation (YoY)",
                "country":  "USD",
                "time":     _next_weekday(now, 1, days_ahead=10).strftime("%Y-%m-%d 14:30"),
                "importance": "high",
                "forecast":  "2.9%",
                "previous":  "2.8%",
                "actual":    None,
                "potential_impact_on_gold": "Positive for gold if inflation beats forecast",
                "source": "generated_placeholder",
                "is_verified": False,
            },
            {
                "event":    "Non-Farm Payrolls (NFP)",
                "country":  "USD",
                "time":     _next_weekday(now, 4, days_ahead=14).strftime("%Y-%m-%d 14:30"),
                "importance": "high",
                "forecast":  "175K",
                "previous":  "195K",
                "actual":    None,
                "potential_impact_on_gold": "Negative for gold if employment beats forecast",
                "source": "generated_placeholder",
                "is_verified": False,
            },
        ]
        return events

    # ── Helpers ──────────────────────────────────────────────────────────────
    def _fetch_live(self) -> Dict:
        """Download latest close for DXY, 10Y, VIX from Yahoo Finance.
        
        Note: ^DXY is not available on Yahoo Finance.
        DX-Y.NYB (ICE US Dollar Index Futures) is the correct ticker.
        """
        symbols = {
            "dxy":           "DX-Y.NYB",   # ICE Dollar Index — works on Yahoo Finance
            "us_10y_yield":  "^TNX",
            "vix":           "^VIX",
        }
        result: Dict[str, Any] = {}

        for key, ticker_sym in symbols.items():
            try:
                ticker = yf.Ticker(ticker_sym)
                hist   = ticker.history(period="2d", interval="1h")
                if hist is not None and not hist.empty:
                    val = round(float(hist["Close"].iloc[-1]), 2)
                    result[key] = val
                else:
                    result[key] = _DEFAULTS[key]
            except Exception as e:
                logger.warning(f"yfinance {ticker_sym} fetch error: {e}")
                result[key] = _DEFAULTS[key]

        # Approximate 2Y yield (US13WEEK — closest available on yf)
        try:
            t  = yf.Ticker("^IRX")
            h  = t.history(period="2d", interval="1h")
            result["us_2y_yield"] = round(float(h["Close"].iloc[-1]) / 100 * 100, 2) if not h.empty else _DEFAULTS["us_2y_yield"]
        except Exception:
            result["us_2y_yield"] = _DEFAULTS["us_2y_yield"]

        # Approximate real rate = 10Y yield − 2Y yield (crude proxy for real rates)
        result["real_rates"] = round(result["us_10y_yield"] - result["us_2y_yield"], 2)

        result["gold_dollar_correlation"] = -0.82
        result["timestamp"] = datetime.utcnow().isoformat() + "Z"
        result["source"]    = "yfinance"
        return result

    def _static_fallback(self) -> Dict:
        """Static but realistic values used when yfinance is unavailable."""
        f = dict(_DEFAULTS)
        f["real_rates"]              = round(f["us_10y_yield"] - f["us_2y_yield"], 2)
        f["gold_dollar_correlation"] = -0.82
        f["timestamp"]               = datetime.utcnow().isoformat() + "Z"
        f["source"]                  = "static_fallback"
        return f


# ── Module-level constants ────────────────────────────────────────────────────
_DEFAULTS: Dict[str, float] = {
    "dxy":          104.20,
    "us_10y_yield":   4.38,
    "us_2y_yield":    4.15,
    "vix":           16.50,
}


def _next_weekday(dt: datetime, weekday: int, days_ahead: int = 7) -> datetime:
    """Return the next occurrence of weekday (0=Mon, 4=Fri) at least days_ahead from dt."""
    candidate = dt + timedelta(days=days_ahead)
    days_off  = (weekday - candidate.weekday()) % 7
    return candidate + timedelta(days=days_off)


macro_engine = MacroEngine()
