# XAU/USD Skfolio walk-forward validation

This is a falsification report, not a trading signal. The Donchian/Chandelier configuration and both cost scenarios are frozen before splitting. Skfolio creates chronological expanding folds with one purged completed trade between train and test; no fold result is used to tune a later rule.

| Fold | Test window (UTC) | Base trades | Base PF | Base return | Stressed trades | Stressed PF | Stressed return | Base screen | Stressed screen |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- | --- |
| 1 | 2025-05-15T05:00:00+00:00 → 2025-08-20T06:00:00+00:00 | 30 | 0.44 | -3.93% | 30 | 0.43 | -4.07% | FAIL | FAIL |
| 2 | 2025-08-21T12:00:00+00:00 → 2025-10-28T13:00:00+00:00 | 30 | 2.15 | 5.09% | 30 | 2.06 | 4.92% | PASS | PASS |
| 3 | 2025-11-03T02:00:00+00:00 → 2026-03-01T23:00:00+00:00 | 30 | 1.51 | 3.03% | 30 | 1.56 | 3.22% | PASS | PASS |
| 4 | 2026-03-02T14:00:00+00:00 → 2026-06-10T13:00:00+00:00 | 30 | 1.3 | 1.68% | 29 | 1.37 | 1.96% | PASS | PASS |
| 5 | 2026-06-11T01:00:00+00:00 → 2026-09-23T12:00:00+00:00 | 30 | 0.53 | -2.76% | 30 | 0.54 | -2.64% | FAIL | FAIL |
| 6 | 2026-09-24T12:00:00+00:00 → 2026-11-20T08:00:00+00:00 | 19 | 1.59 | 1.61% | 19 | 1.49 | 1.38% | PASS | PASS |

## Decision

- Folds: 6; base pass ratio: 67%; stressed pass ratio: 67%.
- Threshold: at least 3 folds and 80% passing under both cost regimes.
- Result: **`NOT_STABLE`**. This is only one input to the global research gate and cannot authorize an order.
