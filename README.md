# GoldTrader AI 🏆📈

**GoldTrader AI** is a research and market-analysis project for **XAU/USD (Gold)**. It combines multi-timeframe technical analysis, macro-economic and news intelligence, structured AI evaluation, a deterministic **Risk Manager**, and a professional web dashboard.

> Research status: the current Donchian/Chandelier rule set has **not** demonstrated a stable out-of-sample edge. Signals are hypotheses for analysis, not financial advice or a promise of return. See [RESEARCH_VALIDATION.md](RESEARCH_VALIDATION.md).

---

## 🚀 Key Features

1. **Three Operational Modes**:
   - **Analysis (Default)**: Continuous market scanning, signal generation (BUY/SELL/WAIT), risk-reward calculation, and reasoning without placing orders.
   - **Semi-Automatic**: Market analysis, signal generation, position size calculation, and order preparation requiring explicit manual confirmation before execution.
   - **Automatic (safety-locked)**: Broker execution is disabled by default and can only use the connected MT5 executable quote; delayed Yahoo/PAXG research feeds cannot authorize an order. An explicit process-level opt-in is also required after validation.
2. **Multi-Timeframe Strategy Engine**:
   - Analyzes **1H** (trend and macro context), **15M** (operational setup and market structure), and **5M** (timing optimization).
   - Combines EMA, RSI, MACD, ATR, Bollinger Bands, and Price Action (Support/Resistance, Liquidity Sweep, BOS/CHOCH).
3. **Macro & News Intelligence**:
   - Monitors DXY, US 10Y/2Y Treasury Yields, VIX, real interest rates, and key economic events (FOMC, CPI, NFP).
   - AI news classifier assessing impact and sentiment for XAU/USD.
4. **Deterministic Risk Manager**:
   - Strict risk per trade (0.25% - 0.50%), max daily loss (1%), max drawdown (5%), max open trades (2), max daily trades (3), and minimum Risk-Reward 1:2.
   - Automatic lot size calculator based on contract specifications.
   - Emergency Stop button.
5. **Backtesting & research**:
   - Historical simulation uses a next-bar fill, bid/ask spread, adverse slippage, commissions, and intrabar protective stops.
   - Metrics are labelled in-sample research results until they pass a walk-forward and out-of-sample validation gate.
6. **Professional Web Dashboard**:
   - Built with Next.js, TypeScript, Tailwind CSS, and Recharts.
   - Dark mode financial terminal layout with live charts, AI market analyst breakdown, economic calendar, signals table, portfolio stats, and bot control panel.

---

## 🛠️ Quick Start

### Backend (FastAPI — canonical entry point)
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
# Run from the project root (alexxx/), not from backend/
cd ..
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

The FastAPI backend starts the **TradingWorker** automatically; it remains in
analysis mode unless the persisted bot state is changed, and broker execution
is safety-locked by default.
Interactive API docs available at http://localhost:8000/docs.

### Offline quantitative validation

The optional research environment has Skfolio for chronological validation and
NautilusTrader for a future **offline** event replay. It does not add a broker
adapter or unlock live orders.

```bash
python3 -m venv venv
venv/bin/pip install -r requirements-research.txt
venv/bin/python deep_backtest.py
venv/bin/python skfolio_walkforward.py
venv/bin/python nautilus_readiness_report.py
venv/bin/python evaluate_research_gate.py
```

The resulting reports are under `reports/`. `NO_GO` is an expected and correct
result when data quality or robustness evidence is inadequate.

### Frontend (Next.js)
```bash
cd frontend
npm install
npm run dev
```

---

## 📄 Documentation
- [Architecture](ARCHITECTURE.md)
- [Installation Guide](INSTALLATION.md)
- [Trading Strategy](TRADING_STRATEGY.md)
- [Risk Management](RISK_MANAGEMENT.md)
- [Backtesting Module](BACKTESTING.md)
