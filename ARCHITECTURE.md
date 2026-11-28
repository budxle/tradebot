# Architecture Documentation - GoldTrader AI

GoldTrader AI is built upon a modular, decoupled architecture ensuring that analytical insights (AI and technical indicators) are strictly separated from execution and risk management controls.

## 🏛️ System Architecture Diagram

```
+------------------------------------------------------------+
|                       Next.js Frontend                     |
|  (Dashboard, Live Charts, Signals, Portfolio, Bot Control) |
+-----------------------------+------------------------------+
                              | REST API / JSON
+-----------------------------v------------------------------+
|                     FastAPI / Python Server                |
+-------+-------------+-------------+-------------+----------+
        |             |             |             |          |
+-------v-----+ +-----v-----+ +-----v-----+ +-----v----+ +--v-------+
| Market Data | | Technical | | Macro &   | | AI       | | Backtest |
| Engine      | | Analysis  | | News      | | Analyst  | | Engine   |
| (MT5 / Sim) | | (Indicators| | Engine   | | (Claude  | |          |
+-------------+ | & Action) | +-----------+ | API)     | +----------+
                +-----+-----+               +-----+----+
                      |                           |
                      +------------+--------------+
                                   |
                       +-----------v------------+
                       | Strategy Engine        |
                       +-----------+------------+
                                   |
                       +-----------v------------+
                       | Risk Manager           | (Deterministic guard)
                       +-----------+------------+
                                   |
                       +-----------v------------+
                       | Execution Engine       | (MT5 Demo Gateway)
                       +------------------------+
```

## 🧩 Core Modules

1. **`market_data`**: Manages connection to MetaTrader 5 terminal via python `MetaTrader5` package or fallback simulation engine providing real-time tick and multi-timeframe OHLCV data.
2. **`technical_analysis`**: Computes EMA (9, 20, 50, 100, 200), SMA, RSI 14, MACD, ATR 14, Bollinger Bands, and identifies Support/Resistance and volatility regimes.
3. **`macro_engine` & `news_engine`**: Tracks DXY, US Treasury yields, VIX, and economic calendar events (FOMC, CPI, NFP) along with sentiment classification.
4. **`ai_analyst`**: Interacts with Anthropic Claude API to generate structured market evaluations (direction, reasoning, risk factors).
5. **`risk_manager`**: Deterministic core enforcing capital protection rules (max risk per trade, daily loss limit, max drawdown, RR >= 1:2) and calculating precise lot sizes.
6. **`execution_engine`**: Manages order placement, modification of SL/TP, and position closing on MetaTrader 5 demo accounts.
7. **`backtesting`**: Simulates historical performance across multi-month datasets with realistic spread and slippage modeling.
