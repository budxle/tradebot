# Backtesting & Validation - GoldTrader AI

The backtesting module simulates strategy execution over historical XAU/USD price action to evaluate quantitative robustness.

---

## 📈 Evaluated Metrics

- **Net Profit**: Total monetary gain/loss after simulated executions.
- **Win Rate**: Percentage of winning trades out of total closed trades.
- **Profit Factor**: Gross profits divided by gross losses.
- **Max Drawdown (Max DD)**: Largest peak-to-trough equity decline percentage.
- **Sharpe Ratio**: Risk-adjusted return metric.
- **Expected Value (EV)**: Average mathematical expectation per trade.

## 🔬 Validation Principles

- A close-based signal is filled only at the **next bar open**; it cannot trade
  at a price known only after that bar closed.
- Bid/ask spread (USD/oz), adverse slippage per side and round-trip commission
  are charged. A long exits on bid and a short exits on ask.
- An intrabar high/low can trigger the previously active protective stop. A
  Chandelier stop moved during a bar is active only from the following bar.
- Entry hours and take-profit logic match the strategy configuration: 07:00–
  21:00 UTC for new entries and a target at 8 × ATR from the actual fill.
- Results are explicitly marked `IN_SAMPLE_RESEARCH_ONLY`. A walk-forward,
  out-of-sample and parameter-stability gate is required before any claim about
  the strategy.
