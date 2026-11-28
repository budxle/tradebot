# Trading Strategy — GoldTrader AI v2.0
## Donchian Channel Breakout with Chandelier ATR Trailing Exit

GoldTrader AI implements a **research hypothesis** for XAU/USD (Gold Spot &
Futures): a momentum/breakout rule whose candidate signals are filtered by a
trend regime and trading session.

The former headline results were produced by an optimistic same-bar simulator
and have been withdrawn. The current engine fills at the following bar's open,
charges both sides of the spread, adverse slippage and commission, and honours
intrabar protective stops. Its historical output is in-sample research only;
it does not establish a tradable edge or justify automated execution. See
[RESEARCH_VALIDATION.md](RESEARCH_VALIDATION.md).

---

## 🏛️ Strategy Pillars

### 1. Trend Filter (1H Multi-Timeframe Confluence)
- **Bullish Regime**: EMA 50 > EMA 200. Only long breakout signals are evaluated.
- **Bearish Regime**: EMA 50 < EMA 200. Only short breakdown signals are evaluated.
- **Ranging / Neutral**: When EMAs are intertwined or flat, no new positions are triggered.

### 2. Donchian 20-Period Breakout Trigger
Rather than entering on lagging moving average crossovers, entries require a genuine expansion of volatility:
- **BUY Trigger**: Price closes above the Highest High of the preceding 20 candles (`donchian_high`) while in a 1H Bullish trend.
- **SELL Trigger**: Price closes below the Lowest Low of the preceding 20 candles (`donchian_low`) while in a 1H Bearish trend.

### 3. Dynamic Chandelier ATR Trailing Stop (Letting Winners Run)
Gold is a fat-tailed instrument prone to multi-hundred-dollar expansion moves. Capping gains with a fixed Take Profit target leaves money on the table.
- **Initial Stop Loss**: $Entry \pm 2.0 \times ATR(14)$.
- **Chandelier Trailing Exit**: 
  - For LONG: $\text{Trailing SL} = \max(\text{Trailing SL}, \text{Highest Price Since Entry} - 2.2 \times ATR(14))$.
  - For SHORT: $\text{Trailing SL} = \min(\text{Trailing SL}, \text{Lowest Price Since Entry} + 2.2 \times ATR(14))$.
- The trade is exited **only when the trend structure breaks**, capturing the entirety of major market moves.

### 4. Active Trading Session Filter
Trading is restricted to high-liquidity, high-volume windows:
- **London Session**: 07:00 – 16:00 UTC
- **New York Session**: 13:00 – 21:00 UTC
- **Asian Session (Off-Hours)**: New entries disabled to prevent whipsaws in low-volume consolidations.

---

## 🛡️ Risk Management Guardrails
- **Max Capital at Risk per Trade**: 0.25% – 0.50% of account equity.
- **Max Open Positions**: 2 concurrent trades.
- **Max Daily Loss**: 1.0% (auto-shutdown).
- **Max Drawdown Tolerance**: 5.0%.
- **Emergency Stop**: One-click kill switch in the Web Dashboard.
