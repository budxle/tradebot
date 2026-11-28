"""
NewsEngine — real financial news via public RSS feeds with keyword classification.

Sources (all free, no API key required):
  - Reuters (Economy)
  - Investing.com (Gold)
  - FXStreet (Gold, Commodities)
  - MarketWatch (Metals)

Each article is auto-classified for XAU/USD sentiment and impact level
using a simple keyword-based heuristic (no AI call required).
Results are cached for 10 minutes.
"""
import logging
import time
from datetime import datetime
from typing import List, Dict, Optional

logger = logging.getLogger(__name__)

FEEDPARSER_AVAILABLE = False
try:
    import feedparser
    FEEDPARSER_AVAILABLE = True
except ImportError:
    logger.warning("feedparser not installed — news engine uses static fallback. Run: pip install feedparser")

# ── RSS feeds ──────────────────────────────────────────────────────────────
RSS_FEEDS = [
    {
        "name":  "Reuters Economy",
        "url":   "https://feeds.reuters.com/reuters/businessNews",
        "source": "Reuters",
    },
    {
        "name":  "FXStreet Gold",
        "url":   "https://www.fxstreet.com/rss/news",
        "source": "FXStreet",
    },
    {
        "name":  "Investing.com Commodities",
        "url":   "https://www.investing.com/rss/news_14.rss",
        "source": "Investing.com",
    },
    {
        "name":  "MarketWatch Top Stories",
        "url":   "https://feeds.marketwatch.com/marketwatch/topstories/",
        "source": "MarketWatch",
    },
]

# Keywords that indicate relevance to XAU/USD
GOLD_KEYWORDS   = ["gold", "xau", "precious metal", "bullion", "oz", "ounce", "gld", "gc=f"]
POSITIVE_KW     = ["safe haven", "rally", "rise", "gains", "higher", "support", "demand",
                   "inflation", "uncertainty", "geopolit", "tension", "war", "conflict",
                   "rate cut", "dovish", "weak dollar", "dxy falls"]
NEGATIVE_KW     = ["rate hike", "hawkish", "dollar strengthen", "dxy rises", "selloff",
                   "decline", "drops", "falls", "lower", "pressure", "risk on",
                   "strong payrolls", "strong jobs", "beat expectations"]
HIGH_IMPACT_KW  = ["fomc", "federal reserve", "fed", "nonfarm", "nfp", "cpi", "inflation",
                   "gdp", "powell", "rate decision", "treasury", "yield"]

_CACHE_TTL = 600.0   # 10 minutes


class NewsEngine:
    def __init__(self):
        self._cache:    Optional[List[Dict]] = None
        self._cache_ts: float = 0.0
        self._source_mode: str = "not_loaded"

    def get_latest_news(self, max_articles: int = 10) -> List[Dict]:
        """Return up to max_articles classified XAU/USD relevant news items."""
        now = time.time()
        if self._cache is not None and (now - self._cache_ts) < _CACHE_TTL:
            return self._cache[:max_articles]

        articles = []
        if FEEDPARSER_AVAILABLE:
            articles = self._fetch_from_rss(max_articles * 3)

        if not articles:
            articles = self._static_fallback()
            self._source_mode = "static_fallback"
        else:
            self._source_mode = "rss"

        self._cache    = articles
        self._cache_ts = time.time()
        return articles[:max_articles]

    def get_status(self) -> Dict:
        """Return retrieval provenance without treating fallback copy as news."""
        age = max(0.0, time.time() - self._cache_ts) if self._cache is not None else None
        return {
            "source": self._source_mode,
            "cache_age_seconds": round(age, 1) if age is not None else None,
            "cache_ttl_seconds": _CACHE_TTL,
            "is_fallback": self._source_mode == "static_fallback",
        }

    # ── RSS fetch ─────────────────────────────────────────────────────────
    def _fetch_from_rss(self, limit: int) -> List[Dict]:
        raw: List[Dict] = []
        article_id = 1

        for feed_cfg in RSS_FEEDS:
            try:
                feed = feedparser.parse(feed_cfg["url"])
                for entry in feed.entries[:5]:
                    title   = getattr(entry, "title",   "")
                    summary = getattr(entry, "summary", "")
                    link    = getattr(entry, "link",    "#")
                    pub     = getattr(entry, "published", "")

                    text_lower = (title + " " + summary).lower()
                    if not self._is_relevant(text_lower):
                        continue

                    sentiment, explanation = self._classify_sentiment(text_lower)
                    impact                 = self._classify_impact(text_lower)

                    raw.append({
                        "id":          article_id,
                        "timestamp":   pub or datetime.utcnow().isoformat(),
                        "title":       title,
                        "source":      feed_cfg["source"],
                        "url":         link,
                        "impact":      impact,
                        "sentiment":   sentiment,
                        "explanation": explanation,
                    })
                    article_id += 1
                    if len(raw) >= limit:
                        break
            except Exception as e:
                logger.warning(f"RSS fetch error ({feed_cfg['name']}): {e}")

            if len(raw) >= limit:
                break

        return raw

    # ── Heuristic classifiers ─────────────────────────────────────────────
    def _is_relevant(self, text: str) -> bool:
        return any(kw in text for kw in GOLD_KEYWORDS + HIGH_IMPACT_KW)

    def _classify_sentiment(self, text: str):
        pos = sum(1 for kw in POSITIVE_KW if kw in text)
        neg = sum(1 for kw in NEGATIVE_KW if kw in text)
        if pos > neg:
            return "positive", "Safe-haven or inflation dynamics support gold prices."
        if neg > pos:
            return "negative", "Risk-on sentiment or stronger dollar pressures gold."
        return "neutral", "Mixed signals; market awaiting clearer catalysts."

    def _classify_impact(self, text: str) -> str:
        return "high" if any(kw in text for kw in HIGH_IMPACT_KW) else "medium"

    # ── Static fallback ────────────────────────────────────────────────────
    def _static_fallback(self) -> List[Dict]:
        now = datetime.utcnow().isoformat()
        return [
            {
                "id": 1,
                "timestamp": now,
                "title": "Live XAU/USD news feed unavailable",
                "source": "Static fallback",
                "url": "#",
                "impact": "unknown",
                "sentiment": "neutral",
                "explanation": "No current news claim is shown until a verified RSS source responds.",
                "is_fallback": True,
            }
        ]


news_engine = NewsEngine()
