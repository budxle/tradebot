# XAU/USD strategy tournament

## Protocol

Candidates and acceptance criteria were fixed before the run. The 2026 segment is a chronological holdout, not a source of parameters. A candidate needs at least 30 holdout trades, positive return, PF ≥ 1.15, max drawdown ≤ 10%, and PF > 1.0 under stressed costs. Passing this screen would still not be proof of tradability.

| Candidate | Timeframe | Holdout trades | Base PF | Base return | Base DD | Stressed PF | Verdict |
| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |
| H1_legacy_breakout | 1H | 89 | 1.26 | 4.16% | 4.51% | 1.27 | PASS_SCREEN |
| H4_medium_term_trend | 4H | 14 | 2.1 | 3.83% | 2.79% | 2.07 | REJECTED: fewer than 30 holdout trades |
| D1_long_term_trend | 24H | 2 | 5.94 | 0.94% | 1.74% | 5.76 | REJECTED: fewer than 30 holdout trades |

## Interpretation

No candidate should be deployed from this screening alone. The local Yahoo snapshot has material missing data and is too short for a credible gold-trend claim. Any `PASS_SCREEN` result would require confirmation on independent, broker-quality bid/ask data and an untouched final holdout.
