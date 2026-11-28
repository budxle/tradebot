import logging
from typing import Dict, Any
from backend.app.agents.base_agent import BaseAgent
from backend.app.market_data.engine import market_data_engine
from backend.app.technical_analysis.engine import technical_engine

logger = logging.getLogger(__name__)

class TechnicalAgent(BaseAgent):
    def __init__(self, api_key: str = ""):
        super().__init__(api_key, "claude-3-5-haiku-20241022")

    def run(self, context: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Executes Donchian Breakout + Chandelier Trailing Exit analysis.
        """
        candles_1h = market_data_engine.get_historical_candles("1H", count=100)
        candles_15m = market_data_engine.get_historical_candles("15M", count=60)

        tech_1h = technical_engine.analyze_market_structure(candles_1h)
        tech_15m = technical_engine.analyze_market_structure(candles_15m)

        trend_1h = tech_1h.get("trend", "sideways")
        trend_15m = tech_15m.get("trend", "sideways")
        price = tech_15m.get("current_price", 3660.0)
        atr = tech_15m.get("atr", 8.0) or 8.0
        d_high = tech_15m.get("donchian_high", price + 10.0)
        d_low  = tech_15m.get("donchian_low",  price - 10.0)

        if trend_1h == "bullish" and price >= (d_high - 0.5):
            direction = "LONG"
            sl = round(price - (atr * 2.0), 2)
            trailing_sl = round(price - (atr * 2.2), 2)
            tp1 = round(price + (atr * 3.5), 2)
            tp2 = round(price + (atr * 5.0), 2)
            entry_zone = [round(price - 1.0, 2), round(price + 1.0, 2)]
        elif trend_1h == "bearish" and price <= (d_low + 0.5):
            direction = "SHORT"
            sl = round(price + (atr * 2.0), 2)
            trailing_sl = round(price + (atr * 2.2), 2)
            tp1 = round(price - (atr * 3.5), 2)
            tp2 = round(price - (atr * 5.0), 2)
            entry_zone = [round(price - 1.0, 2), round(price + 1.0, 2)]
        else:
            direction = "NONE"
            sl = round(price - (atr * 2.0), 2)
            trailing_sl = round(price - (atr * 2.2), 2)
            tp1 = round(price + (atr * 2.5), 2)
            tp2 = round(price + (atr * 4.0), 2)
            entry_zone = [round(price - 1.0, 2), round(price + 1.0, 2)]

        return {
            "strategy": "Donchian Chandelier Breakout",
            "trend_h4": trend_1h,
            "trend_m15": trend_15m,
            "setup_direction": direction,
            "entry_zone": entry_zone,
            "technical_sl": sl,
            "trailing_stop": trailing_sl,
            "tp1": tp1,
            "tp2": tp2,
            "atr_value": atr,
            "donchian_high": d_high,
            "donchian_low": d_low,
            "rsi": tech_15m.get("rsi", 50.0),
            "signal_strength": tech_15m.get("signal_strength", 50),
        }
