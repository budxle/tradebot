# XAU/USD deep backtest report

## Scope and decision

This is a historical research result, not a trading signal or a deployment approval. The strategy is rejected for automated use unless it later passes independent out-of-sample validation.

## Dataset quality

- Coverage: 2024-07-05T04:00:00+00:00 to 2026-11-24T11:35:38+00:00
- Valid OHLC candles: 13,779; missing OHLC rows: 3,631; invalid OHLC rows: 0.
- Gaps >1h: 610 (2h: 466; >24h: 137; max: 80.0h).
- Consequence: this Yahoo snapshot is acceptable for hypothesis screening, not for broker-grade execution validation.

## Whole-sample conservative result

- Trades: 185; return: 31.7%; PF: 1.69; max DD: 8.16%; win rate: 43.24%.
- Per-trade Sharpe: 0.16; expectancy: $17.14; naive t-stat: 2.175.
- Model: next-bar-open entry, bid/ask spread, adverse slippage, commission, and no same-bar trailing-stop hindsight.

## Calendar robustness

| Period | Candles | Trades | PF | Return | Max DD |
| --- | ---: | ---: | ---: | ---: | ---: |
| 2024 H2 | 2839 | 41 | 0.76 | -3.03% | 8.16% |
| 2025 H1 | 2868 | 37 | 1.19 | 1.53% | 3.85% |
| 2025 H2 | 2893 | 38 | 2.53 | 13.07% | 3.09% |
| 2026 YTD | 5179 | 58 | 2.28 | 15.08% | 5.0% |

### Directional stability by period (exploratory)

| Period | Buy PF | Sell PF |
| --- | ---: | ---: |
| 2024 H2 | 0.71 | 0.88 |
| 2025 H1 | 1.1 | 1.44 |
| 2025 H2 | 2.96 | 0.76 |
| 2026 YTD | 1.85 | 2.59 |

## Cost stress

| Scenario | PF | Return | Max DD |
| --- | ---: | ---: | ---: |
| base | 1.69 | 31.7% | 8.16% |
| stressed | 1.54 | 24.32% | 8.31% |
| severe | 1.47 | 21.35% | 8.46% |

## Block-bootstrap Monte Carlo

- 5,000 paths, 5-trade blocks, fixed seed 20261127.
- Probability of loss: 1.82%; terminal return P5/median/P95: 5.71% / 31.63% / 65.6%.
- Maximum drawdown median/P95: 6.15% / 11.44%.

## Interpretation

If one calendar segment is materially negative, costs erase the result, or P95 drawdown exceeds the predeclared risk budget, the correct outcome is `NO DEPLOY`, not parameter tuning. The current report is designed to falsify, not market, the strategy.

## Exploratory attribution (not a rule-selection result)

| Group | Trades | Win rate | PF | Expectancy |
| --- | ---: | ---: | ---: | ---: |
| by_direction: BUY | 119 | 41.18% | 1.51 | $12.82 |
| by_direction: SELL | 66 | 46.97% | 2.0 | $24.92 |
| by_exit_reason: protective_stop | 185 | 43.24% | 1.69 | $17.14 |
| by_entry_session: London_07_12_UTC | 95 | 47.37% | 1.72 | $17.63 |
| by_entry_session: NY_overlap_13_16_UTC | 90 | 38.89% | 1.66 | $16.62 |
| by_entry_session: NY_afternoon_17_20_UTC | 0 | 0.0% | n/a | $0.0 |
