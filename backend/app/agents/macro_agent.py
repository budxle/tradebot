import logging
from typing import Dict, Any
from backend.app.agents.base_agent import BaseAgent
from backend.app.macro_engine.engine import macro_engine
from backend.app.news_engine.engine import news_engine

logger = logging.getLogger(__name__)

class MacroAgent(BaseAgent):
    def __init__(self, api_key: str = ""):
        super().__init__(api_key, "grok-beta")

    def run(self, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Analyzes live macroeconomic data and classified news sentiment.
        """
        macro = macro_engine.get_macro_indicators()
        news = news_engine.get_latest_news()

        dxy = macro.get("dxy", 104.2)
        vix = macro.get("vix", 16.5)
        yield_10y = macro.get("us_10y_yield", 4.38)

        # Quantitative sentiment scoring
        sentiment_score = 0
        if dxy < 103.0:
            sentiment_score += 3
        elif dxy > 105.5:
            sentiment_score -= 3

        if vix > 20.0:
            sentiment_score += 3  # safe-haven boost
        elif vix < 13.0:
            sentiment_score -= 1  # complacent risk-on

        for n in news[:5]:
            s = n.get("sentiment")
            if s == "positive":
                sentiment_score += 1
            elif s == "negative":
                sentiment_score -= 1

        sentiment_score = max(-10, min(10, sentiment_score))

        key_catalysts = []
        for n in news[:3]:
            key_catalysts.append(n.get("title", ""))

        high_impact = any(n.get("impact") == "high" for n in news[:3])

        summary = (
            f"Macro bias: DXY at {dxy}, 10Y Yield at {yield_10y}%, VIX at {vix}. "
            f"{'Strong safe-haven gold demand.' if sentiment_score > 0 else 'Dollar strength creating headwinds for bullion.' if sentiment_score < 0 else 'Balanced macro sentiment.'}"
        )

        return {
            "sentiment_score": sentiment_score,
            "dxy_correlation": "negative",
            "key_catalysts": key_catalysts or ["FOMC Minutes", "US CPI"],
            "high_impact_news_in_2h": high_impact,
            "summary": summary
        }
