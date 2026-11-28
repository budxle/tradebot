"""
TechnicalAnalysisEngine — full indicator suite for XAU/USD multi-timeframe analysis.

Indicators:
  EMA   : 9, 20, 50, 100, 200
  RSI   : 14-period
  MACD  : 12/26/9
  ATR   : 14-period
  Bollinger Bands : 20-period, 2 std-dev
  Support / Resistance : rolling pivot from last 30 candles
  Market Structure : trend classification, volatility regime, momentum
"""
import math
import logging
from typing import List, Dict, Any

logger = logging.getLogger(__name__)


class TechnicalAnalysisEngine:

    # ─────────────────────────── Core Indicators ──────────────────────────────

    def calculate_sma(self, prices: List[float], period: int) -> List[float]:
        result = []
        for i in range(len(prices)):
            if i < period - 1:
                result.append(prices[i])
            else:
                result.append(sum(prices[i - period + 1: i + 1]) / period)
        return result

    def calculate_ema(self, prices: List[float], period: int) -> List[float]:
        if not prices:
            return []
        k = 2 / (period + 1)
        ema = [prices[0]]
        for p in prices[1:]:
            ema.append(p * k + ema[-1] * (1 - k))
        return ema

    def calculate_rsi(self, prices: List[float], period: int = 14) -> List[float]:
        if len(prices) < period + 1:
            return [50.0] * len(prices)
        deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
        gains  = [d if d > 0 else 0.0 for d in deltas]
        losses = [-d if d < 0 else 0.0 for d in deltas]

        avg_gain = sum(gains[:period]) / period
        avg_loss = sum(losses[:period]) / period
        rsi = [50.0] * (period + 1)

        for i in range(period, len(deltas)):
            avg_gain = (avg_gain * (period - 1) + gains[i]) / period
            avg_loss = (avg_loss * (period - 1) + losses[i]) / period
            if avg_loss == 0:
                rsi.append(100.0)
            else:
                rs = avg_gain / avg_loss
                rsi.append(round(100.0 - (100.0 / (1.0 + rs)), 2))

        return rsi

    def calculate_macd(self, prices: List[float],
                       fast: int = 12, slow: int = 26, signal: int = 9
                       ) -> Dict[str, List[float]]:
        """Returns {'macd': [...], 'signal': [...], 'histogram': [...]}."""
        if len(prices) < slow:
            n = len(prices)
            return {"macd": [0.0] * n, "signal": [0.0] * n, "histogram": [0.0] * n}
        ema_fast   = self.calculate_ema(prices, fast)
        ema_slow   = self.calculate_ema(prices, slow)
        macd_line  = [round(f - s, 4) for f, s in zip(ema_fast, ema_slow)]
        signal_line = self.calculate_ema(macd_line, signal)
        histogram   = [round(m - s, 4) for m, s in zip(macd_line, signal_line)]
        return {"macd": macd_line, "signal": signal_line, "histogram": histogram}

    def calculate_atr(self, highs: List[float], lows: List[float],
                      closes: List[float], period: int = 14) -> List[float]:
        if len(closes) < 2:
            return [5.0] * len(closes)
        tr_list = [highs[0] - lows[0]]
        for i in range(1, len(closes)):
            tr = max(
                highs[i] - lows[i],
                abs(highs[i] - closes[i - 1]),
                abs(lows[i] - closes[i - 1]),
            )
            tr_list.append(tr)
        return self.calculate_sma(tr_list, period)

    def calculate_bollinger(self, prices: List[float],
                            period: int = 20, num_std: float = 2.0
                            ) -> Dict[str, List[float]]:
        """Returns {'upper': [...], 'middle': [...], 'lower': [...]}."""
        middle = self.calculate_sma(prices, period)
        upper, lower = [], []
        for i in range(len(prices)):
            if i < period - 1:
                upper.append(prices[i])
                lower.append(prices[i])
            else:
                window = prices[i - period + 1: i + 1]
                std    = math.sqrt(sum((x - middle[i]) ** 2 for x in window) / period)
                upper.append(round(middle[i] + num_std * std, 2))
                lower.append(round(middle[i] - num_std * std, 2))
        return {"upper": upper, "middle": middle, "lower": lower}

    def calculate_donchian(self, highs: List[float], lows: List[float], period: int = 20) -> Dict[str, float]:
        """Calculates Donchian Channel upper (high), lower (low), and middle (mid)."""
        if not highs or not lows:
            return {"high": 0.0, "low": 0.0, "mid": 0.0}
        window_highs = highs[-period:] if len(highs) >= period else highs
        window_lows  = lows[-period:]  if len(lows) >= period  else lows
        d_high = round(max(window_highs), 2)
        d_low  = round(min(window_lows), 2)
        d_mid  = round((d_high + d_low) / 2.0, 2)
        return {"high": d_high, "low": d_low, "mid": d_mid}

    def calculate_adx(self, highs: List[float], lows: List[float], closes: List[float], period: int = 14) -> float:
        """Calculates ADX to filter ranging vs trending markets."""
        if len(closes) < period * 2:
            return 20.0  # Default neutral

        tr_list = []
        plus_dm = []
        minus_dm = []

        for i in range(1, len(closes)):
            tr = max(highs[i] - lows[i], abs(highs[i] - closes[i-1]), abs(lows[i] - closes[i-1]))
            pdm = highs[i] - highs[i-1] if (highs[i] - highs[i-1] > lows[i-1] - lows[i]) else 0
            mdm = lows[i-1] - lows[i] if (lows[i-1] - lows[i] > highs[i] - highs[i-1]) else 0

            tr_list.append(tr)
            plus_dm.append(max(pdm, 0))
            minus_dm.append(max(mdm, 0))

        # Smoothing semplice (Wilder's smoothing)
        atr = sum(tr_list[-period:]) / period
        pdi = 100 * (sum(plus_dm[-period:]) / period) / atr if atr > 0 else 0
        mdi = 100 * (sum(minus_dm[-period:]) / period) / atr if atr > 0 else 0

        adx = abs(pdi - mdi) / (pdi + mdi) * 100 if (pdi + mdi) > 0 else 0
        return round(adx, 2)

    # ─────────────────────────── Main Analysis ────────────────────────────────

    def analyze_market_structure(self, candles: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Full multi-indicator analysis of a candle list.

        Returns:
          trend         : 'bullish' | 'bearish' | 'sideways'
          support       : float
          resistance    : float
          volatility    : 'low' | 'normal' | 'high'
          current_price : float
          atr           : float (latest ATR value)
          rsi           : float (latest RSI)
          macd_hist     : float (latest MACD histogram — positive = bullish momentum)
          bb_position   : 'above_upper' | 'near_upper' | 'middle' | 'near_lower' | 'below_lower'
          ema_stack     : dict  {9, 20, 50, 200}
          momentum      : 'accelerating' | 'decelerating' | 'neutral'
          signal_strength : 0-100  (composite score)
        """
        if not candles or len(candles) < 20:
            return self._empty_analysis()

        closes = [c["close"] for c in candles]
        highs  = [c["high"]  for c in candles]
        lows   = [c["low"]   for c in candles]

        current_price = closes[-1]

        # ── EMAs ──────────────────────────────────────────────────────────────
        ema9   = self.calculate_ema(closes, 9)[-1]  if len(closes) >= 9   else current_price
        ema20  = self.calculate_ema(closes, 20)[-1] if len(closes) >= 20  else current_price
        ema50  = self.calculate_ema(closes, 50)[-1] if len(closes) >= 50  else current_price
        ema200 = self.calculate_ema(closes, 200)[-1] if len(closes) >= 200 else current_price

        # ── Trend: EMA alignment ──────────────────────────────────────────────
        if current_price > ema20 > ema50 and (len(closes) < 200 or ema50 > ema200):
            trend = "bullish"
        elif current_price < ema20 < ema50 and (len(closes) < 200 or ema50 < ema200):
            trend = "bearish"
        else:
            trend = "sideways"

        # ── Support / Resistance (pivot of last 30 bars) ──────────────────────
        window      = candles[-30:]
        support     = round(min(c["low"]  for c in window), 2)
        resistance  = round(max(c["high"] for c in window), 2)

        # ── ATR ───────────────────────────────────────────────────────────────
        atr_series = self.calculate_atr(highs, lows, closes, 14)
        atr        = round(atr_series[-1], 2) if atr_series else 8.0
        mean_atr   = sum(atr_series) / len(atr_series) if atr_series else atr
        if atr > mean_atr * 1.4:
            volatility = "high"
        elif atr < mean_atr * 0.65:
            volatility = "low"
        else:
            volatility = "normal"

        # ── RSI ───────────────────────────────────────────────────────────────
        rsi_series = self.calculate_rsi(closes, 14)
        rsi        = round(rsi_series[-1], 2) if rsi_series else 50.0

        # ── MACD ──────────────────────────────────────────────────────────────
        macd_data  = self.calculate_macd(closes)
        macd_hist  = round(macd_data["histogram"][-1], 4)
        macd_prev  = round(macd_data["histogram"][-2], 4) if len(macd_data["histogram"]) > 1 else macd_hist

        # ── Bollinger Bands ───────────────────────────────────────────────────
        bb         = self.calculate_bollinger(closes)
        bb_upper   = bb["upper"][-1]
        bb_lower   = bb["lower"][-1]
        bb_mid     = bb["middle"][-1]
        bb_width   = bb_upper - bb_lower

        if   current_price > bb_upper:  bb_position = "above_upper"
        elif current_price > bb_mid + bb_width * 0.25: bb_position = "near_upper"
        elif current_price < bb_lower:  bb_position = "below_lower"
        elif current_price < bb_mid - bb_width * 0.25: bb_position = "near_lower"
        else:                           bb_position = "middle"

        # ── Momentum ──────────────────────────────────────────────────────────
        if abs(macd_hist) > abs(macd_prev) * 1.1:
            momentum = "accelerating"
        elif abs(macd_hist) < abs(macd_prev) * 0.9:
            momentum = "decelerating"
        else:
            momentum = "neutral"

        # ── Donchian Channel (20 periods) & Chandelier Levels ─────────────────
        donchian = self.calculate_donchian(highs[:-1] if len(highs) > 20 else highs,
                                           lows[:-1] if len(lows) > 20 else lows, 20)
        donchian_high = donchian["high"]
        donchian_low  = donchian["low"]
        donchian_mid  = donchian["mid"]

        # Breakout state
        if current_price >= donchian_high:
            breakout_state = "bullish_breakout"
        elif current_price <= donchian_low:
            breakout_state = "bearish_breakout"
        else:
            breakout_state = "ranging"

        # Chandelier Exit Trailing Levels
        recent_highest = max(highs[-20:]) if len(highs) >= 20 else current_price
        recent_lowest  = min(lows[-20:]) if len(lows) >= 20 else current_price
        chandelier_long  = round(recent_highest - (atr * 3.0), 2)
        chandelier_short = round(recent_lowest + (atr * 3.0), 2)

        # ── ADX ───────────────────────────────────────────────────────────────
        adx = self.calculate_adx(highs, lows, closes, 14)

        # ── Signal Strength (0–100 composite score) ───────────────────────────
        score = 50
        # ADX Filter: Aumenta forza solo se trend > 25
        trend_strength = "trending" if adx > 25 else "ranging"
        if trend == "bullish":
            score += 15
            if rsi > 50 and rsi < 70:    score += 10
            if macd_hist > 0:            score += 10
            if breakout_state == "bullish_breakout": score += 15
            elif bb_position in ("near_lower", "middle"): score += 5
            if momentum == "accelerating": score += 5
        elif trend == "bearish":
            score -= 15
            if rsi < 50 and rsi > 30:    score -= 10
            if macd_hist < 0:            score -= 10
            if breakout_state == "bearish_breakout": score -= 15
            elif bb_position in ("near_upper", "middle"): score -= 5
            if momentum == "accelerating": score -= 5
        signal_strength = max(0, min(100, score))

        return {
            "trend":           trend,
            "support":         support,
            "resistance":      resistance,
            "volatility":      volatility,
            "current_price":   round(current_price, 2),
            "atr":             atr,
            "rsi":             rsi,
            "macd_hist":       macd_hist,
            "bb_position":     bb_position,
            "bb_upper":        round(bb_upper, 2),
            "bb_lower":        round(bb_lower, 2),
            "donchian_high":   donchian_high,
            "donchian_low":    donchian_low,
            "donchian_mid":    donchian_mid,
            "breakout_state":  breakout_state,
            "chandelier_long": chandelier_long,
            "chandelier_short": chandelier_short,
            "ema_stack":       {"ema9": round(ema9, 2), "ema20": round(ema20, 2),
                                "ema50": round(ema50, 2), "ema200": round(ema200, 2)},
            "momentum":        momentum,
            "adx":             adx,
            "trend_strength":  trend_strength,
            "signal_strength": signal_strength,
        }

    def _empty_analysis(self) -> Dict[str, Any]:
        return {
            "trend":           "sideways",
            "support":         3650.0,
            "resistance":      3670.0,
            "volatility":      "normal",
            "current_price":   3660.0,
            "atr":             8.0,
            "rsi":             50.0,
            "macd_hist":       0.0,
            "bb_position":     "middle",
            "bb_upper":        3675.0,
            "bb_lower":        3645.0,
            "donchian_high":   3670.0,
            "donchian_low":    3650.0,
            "donchian_mid":    3660.0,
            "breakout_state":  "ranging",
            "chandelier_long": 3642.4,
            "chandelier_short": 3677.6,
            "ema_stack":       {"ema9": 3660.0, "ema20": 3660.0,
                                "ema50": 3660.0, "ema200": 3660.0},
            "momentum":        "neutral",
            "signal_strength": 50,
        }


technical_engine = TechnicalAnalysisEngine()
