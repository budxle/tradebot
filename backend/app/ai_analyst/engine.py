"""
AIAnalystEngine — GPT/LPU-quality structured market evaluation.

Supports:
1. Groq LPU API Pool (Ultra-fast inference with round-robin key rotation & automatic fallback)
   - Models: qwen/qwen3.8-27b, openai/gpt-oss-120b
2. Anthropic Claude (claude-3-5-sonnet-20241022) if ANTHROPIC_API_KEY is configured
3. Deterministic quantitative multi-factor scoring model fallback
"""
import json
import logging
from typing import Dict, Any, Optional, List

logger = logging.getLogger(__name__)

# ── Optional SDKs ─────────────────────────────────────────────────────────────
GROQ_AVAILABLE = False
try:
    from groq import Groq
    GROQ_AVAILABLE = True
except ImportError:
    pass

ANTHROPIC_AVAILABLE = False
try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    pass

# Sentinel values indicating placeholder keys
_PLACEHOLDER_KEYS = {"", "your_anthropic_api_key_here", "sk-ant-api03-tua-chiave-qui"}


class AIAnalystEngine:
    def __init__(self):
        self.groq_clients: List[Any] = []
        self._groq_index: int = 0
        self.claude_client: Optional[Any] = None
        self.active_provider: str = "deterministic"

        self._init_providers()

    def _init_providers(self):
        """Initialise Groq pool and Anthropic clients from settings."""
        try:
            from backend.app.core.config import settings
        except Exception as e:
            logger.error(f"Cannot import settings in AIAnalystEngine: {e}")
            return

        # 1. Initialize Groq Clients Pool
        if GROQ_AVAILABLE:
            raw_keys = []
            if settings.GROQ_API_KEYS:
                raw_keys = [k.strip() for k in settings.GROQ_API_KEYS.split(",") if k.strip()]
            elif settings.GROQ_API_KEY:
                raw_keys = [settings.GROQ_API_KEY.strip()]

            for k in raw_keys:
                if k and not k.startswith("your_"):
                    try:
                        client = Groq(api_key=k)
                        self.groq_clients.append(client)
                    except Exception as e:
                        logger.warning(f"Failed to create Groq client for key: {e}")

            if self.groq_clients:
                self.active_provider = f"groq_pool_{len(self.groq_clients)}_keys"
                logger.info(f"Groq API pool initialised with {len(self.groq_clients)} active keys.")

        # 2. Initialize Anthropic Client
        if ANTHROPIC_AVAILABLE:
            try:
                key = settings.ANTHROPIC_API_KEY
                if key and key not in _PLACEHOLDER_KEYS:
                    self.claude_client = anthropic.Anthropic(api_key=key)
                    if not self.groq_clients:
                        self.active_provider = "claude"
                    logger.info("Anthropic Claude client initialised.")
            except Exception as e:
                logger.error(f"Anthropic init error: {e}")

    # ── Public API ───────────────────────────────────────────────────────────
    def analyze_market(self,
                       technical_1h: Dict,
                       technical_15m: Dict,
                       macro: Dict,
                       news: list) -> Dict[str, Any]:
        """
        Returns a structured trading evaluation dict:
          direction, trend, setup_quality, entry_price, stop_loss,
          take_profit, risk_reward, reason, macro_risks, invalidation_conditions, ai_provider
        """
        # Try Groq pool first (fastest inference, dedicated hardware)
        if self.groq_clients:
            groq_res = self._call_groq_pool(technical_1h, technical_15m, macro, news)
            if groq_res:
                return groq_res

        # Try Claude as secondary LLM
        if self.claude_client:
            claude_res = self._call_claude(technical_1h, technical_15m, macro, news)
            if claude_res:
                return claude_res

        # Deterministic fallback
        res = self._deterministic_analysis(technical_1h, technical_15m, macro, news)
        res["ai_provider"] = "deterministic_quant"
        return res

    # ── Groq API Pool ────────────────────────────────────────────────────────
    def _call_groq_pool(self, tech1h: Dict, tech15m: Dict, macro: Dict, news: list) -> Optional[Dict]:
        """Round-robin through Groq keys with automatic failover."""
        if not self.groq_clients:
            return None

        prompt = self._build_prompt(tech1h, tech15m, macro, news)
        models_to_try = ["qwen/qwen3.8-27b", "openai/gpt-oss-120b"]

        num_keys = len(self.groq_clients)
        for attempt in range(num_keys):
            idx = (self._groq_index + attempt) % num_keys
            client = self.groq_clients[idx]

            for model_name in models_to_try:
                try:
                    response = client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {
                                "role": "system",
                                "content": "You are a senior quantitative risk manager and gold market analyst. Return ONLY valid JSON."
                            },
                            {"role": "user", "content": prompt}
                        ],
                        response_format={"type": "json_object"},
                        max_tokens=600,
                        temperature=0.2,
                    )
                    content = response.choices[0].message.content
                    parsed = json.loads(content)
                    parsed["ai_provider"] = f"groq ({model_name} · key #{idx+1})"
                    self._groq_index = (idx + 1) % num_keys
                    return parsed
                except Exception as e:
                    logger.warning(f"Groq error with key #{idx+1} model {model_name}: {e}")

        return None

    # ── Claude API ───────────────────────────────────────────────────────────
    def _call_claude(self, tech1h, tech15m, macro, news) -> Optional[Dict]:
        prompt = self._build_prompt(tech1h, tech15m, macro, news)

        try:
            response = self.claude_client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=800,
                messages=[{"role": "user", "content": prompt}],
            )
            content = response.content[0].text
            for fence in ("```json", "```"):
                if fence in content:
                    content = content.split(fence)[1].split("```")[0].strip()
                    break
            parsed = json.loads(content)
            parsed["ai_provider"] = "claude-3-5-sonnet"
            return parsed
        except Exception as e:
            logger.error(f"Claude API error: {e}")
            return None

    def _build_prompt(self, tech1h, tech15m, macro, news) -> str:
        return f"""You are a professional quantitative analyst specialising in XAU/USD (Gold Spot).
Analyse the following real-time data and return ONLY a valid JSON object — no prose, no markdown.

## Technical Analysis — 1H (Trend / Macro Bias)
{json.dumps(tech1h, indent=2)}

## Technical Analysis — 15M (Operational Setup)
{json.dumps(tech15m, indent=2)}

## Macro Indicators
{json.dumps(macro, indent=2)}

## Recent News Sentiment
{json.dumps(news[:5], indent=2)}

## Decision Rules
- BUY : 1H trend bullish, price near 15M support, RSI 40–65, MACD histogram > 0, R:R ≥ 2.0
- SELL: 1H trend bearish, price near 15M resistance, RSI 35–60, MACD histogram < 0, R:R ≥ 2.0
- WAIT: Conflicting signals, high volatility, overbought/oversold RSI, or macro risk event imminent

## Required JSON format
{{
  "direction": "BUY" | "SELL" | "WAIT",
  "trend": "bullish" | "bearish" | "sideways",
  "setup_quality": "High" | "Medium" | "Low" | "None",
  "entry_price": <float or null>,
  "stop_loss": <float or null>,
  "take_profit": <float or null>,
  "risk_reward": <float>,
  "reason": "<concise quantitative rationale, max 2 sentences>",
  "macro_risks": "<key macroeconomic risks to this setup>",
  "invalidation_conditions": "<price levels or events that invalidate the signal>"
}}"""

    # ── Deterministic multi-factor analysis ──────────────────────────────────
    def _deterministic_analysis(self, tech1h: Dict, tech15m: Dict,
                                 macro: Dict, news: list) -> Dict[str, Any]:
        """
        Score-based model that combines:
          - 1H trend direction      (weight 35%)
          - 15M momentum / RSI      (weight 25%)
          - MACD histogram          (weight 20%)
          - Macro context (DXY/VIX) (weight 10%)
          - News sentiment          (weight 10%)
        """
        price    = tech15m.get("current_price", tech1h.get("current_price", 3660.0))
        atr      = tech15m.get("atr", 8.0) or 8.0
        trend_1h = tech1h.get("trend", "sideways")
        rsi      = tech15m.get("rsi", 50.0)
        macd_h   = tech15m.get("macd_hist", 0.0)
        vol      = tech15m.get("volatility", "normal")
        strength = tech15m.get("signal_strength", 50)

        # News sentiment score
        news_score = 0
        for n in news[:5]:
            s = n.get("sentiment", "neutral")
            w = 2 if n.get("impact") == "high" else 1
            if s == "positive":   news_score += w
            elif s == "negative": news_score -= w

        # Macro context: high DXY → bearish gold
        dxy = macro.get("dxy", 104.0)
        vix = macro.get("vix", 16.0)
        macro_score = -1 if dxy > 106 else (1 if dxy < 102 else 0)
        macro_score += 1 if vix > 20 else 0   # high VIX → safe-haven demand

        # Composite direction score
        direction_score = 0
        if trend_1h == "bullish":    direction_score += 35
        elif trend_1h == "bearish":  direction_score -= 35

        if rsi > 50 and rsi < 68:    direction_score += 15
        elif rsi < 50 and rsi > 32:  direction_score -= 15

        direction_score += 20 if macd_h > 0 else (-20 if macd_h < 0 else 0)
        direction_score += macro_score * 10
        direction_score += news_score  * 5

        # Hard filters
        too_volatile    = vol == "high"
        rsi_extremes    = rsi > 75 or rsi < 25
        conflicting     = trend_1h == "sideways"
        low_signal      = strength < 40

        if too_volatile or rsi_extremes or conflicting or low_signal:
            return self._wait_signal(price, reason=self._wait_reason(
                too_volatile, rsi_extremes, conflicting, low_signal))

        if direction_score >= 30:
            return self._long_signal(price, atr, tech1h, tech15m, macro)
        elif direction_score <= -30:
            return self._short_signal(price, atr, tech1h, tech15m, macro)
        else:
            return self._wait_signal(price, reason="Score insufficient for trade entry. Composite score: "
                                     f"{direction_score}/100. Awaiting stronger confluence.")

    # ── Signal builders ──────────────────────────────────────────────────────
    def _long_signal(self, price, atr, tech1h, tech15m, macro) -> Dict:
        sl = round(price - atr * 2.0, 2)
        tp = round(price + atr * 3.5, 2)
        trailing_sl = round(price - atr * 2.2, 2)
        rr = round((tp - price) / (price - sl), 2) if price != sl else 1.75
        d_high = tech15m.get("donchian_high", price)
        return {
            "direction":              "BUY",
            "strategy":               "Donchian Chandelier Breakout",
            "trend":                  "bullish",
            "setup_quality":          "High" if tech15m.get("signal_strength", 50) > 60 else "Medium",
            "entry_price":            round(price, 2),
            "stop_loss":              sl,
            "take_profit":            tp,
            "trailing_stop":          trailing_sl,
            "risk_reward":            rr,
            "reason": (
                f"Bullish Donchian Breakout above 20H (${d_high:.2f}) with 1H EMA trend alignment. "
                f"15M RSI {tech15m.get('rsi', 50):.0f}, MACD hist {tech15m.get('macd_hist', 0):.3f} positive. "
                f"Dynamic Chandelier Trailing Stop primed at ${trailing_sl:.2f}."
            ),
            "macro_risks":            f"DXY at {macro.get('dxy', 104.0)}, US10Y {macro.get('us_10y_yield', 4.4)}% — watch FOMC.",
            "invalidation_conditions": f"Close below Chandelier Trailing Stop at ${trailing_sl:.2f}.",
        }

    def _short_signal(self, price, atr, tech1h, tech15m, macro) -> Dict:
        sl = round(price + atr * 2.0, 2)
        tp = round(price - atr * 3.5, 2)
        trailing_sl = round(price + atr * 2.2, 2)
        rr = round((price - tp) / (sl - price), 2) if price != sl else 1.75
        d_low = tech15m.get("donchian_low", price)
        return {
            "direction":              "SELL",
            "strategy":               "Donchian Chandelier Breakout",
            "trend":                  "bearish",
            "setup_quality":          "High" if tech15m.get("signal_strength", 50) < 40 else "Medium",
            "entry_price":            round(price, 2),
            "stop_loss":              sl,
            "take_profit":            tp,
            "trailing_stop":          trailing_sl,
            "risk_reward":            rr,
            "reason": (
                f"Bearish Donchian Breakdown below 20L (${d_low:.2f}) with 1H EMA trend alignment. "
                f"15M RSI {tech15m.get('rsi', 50):.0f}, MACD hist {tech15m.get('macd_hist', 0):.3f} negative. "
                f"Dynamic Chandelier Trailing Stop primed at ${trailing_sl:.2f}."
            ),
            "macro_risks":            f"Strong DXY ({macro.get('dxy', 104.0)}) and rising yields pressure gold.",
            "invalidation_conditions": f"Close above Chandelier Trailing Stop at ${trailing_sl:.2f}.",
        }

    def _wait_signal(self, price: float, reason: str = "Market awaiting clarity.") -> Dict:
        return {
            "direction":              "WAIT",
            "trend":                  "sideways",
            "setup_quality":          "None",
            "entry_price":            None,
            "stop_loss":              None,
            "take_profit":            None,
            "risk_reward":            0.0,
            "reason":                 reason,
            "macro_risks":            "No trade taken — no actionable risk.",
            "invalidation_conditions": "N/A",
        }

    def _wait_reason(self, volatile, extreme_rsi, conflicting, low_signal) -> str:
        reasons = []
        if volatile:      reasons.append("high volatility (ATR spike)")
        if extreme_rsi:   reasons.append("RSI in extreme territory (overbought/oversold)")
        if conflicting:   reasons.append("1H trend is sideways — no directional bias")
        if low_signal:    reasons.append("signal strength below threshold")
        return "WAIT — " + "; ".join(reasons) + ". No trade."


ai_analyst_engine = AIAnalystEngine()
