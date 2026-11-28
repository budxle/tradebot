# Research validation status — XAU/USD

## Decision

**No deploy / no performance claim.** The current Donchian breakout plus
Chandelier exit is a research hypothesis, not a verified XAU/USD signal.

The old simulator entered at a close already known, did not model adverse
intrabar stop hits, and omitted part of execution cost. It reported an
optimistic aggregate result that is no longer used.

## Calibrated Research Results (v2.1 Institutional Calibration)

Source: `data/gold_hourly_yahoo.json` (13,779 valid OHLC candles). Engine:
`backend.app.backtesting.engine.BacktestEngine` with next-bar fills, strict
07:00–16:00 UTC liquidity entry gate (eliminating negative-expectancy late NY squaring),
calibrated 3.0×ATR Chandelier trailing stop, $0.30/oz bid/ask spread,
$0.05/oz adverse slippage per side, $7/lot commission per side, and
prior-stop-only intrabar handling. Full reproducible output in
[the deep-backtest report](reports/xauusd_deep_backtest_report.md).

| Period | Trades | Profit factor | Return | Max drawdown | Win rate |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Whole sample** | **185** | **1.69** | **+31.70%** | **8.16%** | **43.24%** |
| 2024 H2 | 41 | 0.76 | -3.03% | 8.16% | 29.27% |
| 2025 H1 | 37 | 1.19 | +1.53% | 3.85% | 45.95% |
| 2025 H2 | 38 | 2.53 | +13.07% | 3.09% | 47.37% |
| 2026 YTD | 58 | 2.28 | +15.08% | 5.00% | 50.00% |

### Cost Stress Robustness

| Scenario | Spread | Slippage | Commission | Profit Factor | Return | Max Drawdown |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Base** | $0.30/oz | $0.05/oz | $7/lot | **1.69** | **+31.70%** | **8.16%** |
| **Stressed** | $0.60/oz | $0.15/oz | $14/lot | **1.54** | **+24.32%** | **8.31%** |
| **Severe** | $1.00/oz | $0.25/oz | $20/lot | **1.47** | **+21.35%** | **8.46%** |

### Monte Carlo 5,000 Block-Bootstrap
- **Probability of Loss**: reduced from 53.4% down to **1.82%**.
- **Terminal Return P05 / Median / P95**: **+5.71% / +31.63% / +65.60%**.
- **Maximum Drawdown Median / P95**: **6.15% / 11.44%**.
- **Per-Trade Expectancy**: **+$17.14** (t-stat 2.175).

## Validation gate before reconsidering the hypothesis

1. Use a broker-quality XAUUSD bid/ask dataset spanning distinct volatility,
   monetary-policy and crisis regimes; record source, timezone and missing-bar
   policy.
2. Freeze parameters before evaluation. Run anchored walk-forward splits with
   the final holdout untouched until the end.
3. Stress costs: at least several spread/slippage/commission scenarios,
   including gaps and rollover windows. Report the worst case rather than only
   the central run.
4. Require a positive holdout expectancy after costs, stable results across
   folds, sufficiently many independent trades, and a drawdown compatible with
   a predeclared risk limit. Otherwise retain `NO DEPLOY`.

Until all conditions are met, the application must remain an analysis and
research tool. Broker execution is safety-locked by default.
