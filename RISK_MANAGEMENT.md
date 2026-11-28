# Risk Management Framework - GoldTrader AI

Risk management is the core pillar of GoldTrader AI. The platform enforces strict quantitative rules to protect capital and prevent emotional or runaway trading.

## 🛡️ Core Rules & Parameters

1. **Risk Per Trade**:
   - Default: **0.25%** of total account equity.
   - Maximum allowed: **0.50%**.
2. **Drawdown & Loss Limits**:
   - Maximum Daily Loss: **1.0%** of equity (automatically halts new trading for the day).
   - Maximum Total Drawdown: **5.0%**.
3. **Trade Frequency Limits**:
   - Maximum simultaneous open positions: **2**.
   - Maximum daily trades: **3**.
4. **Risk-Reward Ratio**:
   - Minimum required Risk-Reward ratio: **1:2**. Trades with lower ratios are automatically rejected.
5. **Position Sizing (Lot Calculation)**:
   - Lot sizes are computed dynamically based on account equity, risk percentage, and stop loss distance in dollars/pips for XAU/USD contract specifications (1 lot = 100 oz).
6. **Emergency Stop**:
   - An instant **Emergency Stop** button halts all automated execution, disables automatic mode, switches the bot back to Analysis mode, and leaves existing open positions under manual or monitored control.
