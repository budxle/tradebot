# XAU/USD quantitative research architecture

## Decision

No framework, foundation model or optimiser can make XAU/USD automatically
profitable. The correct use of external projects is to improve data handling,
simulation and falsification—not to turn a forecast into an order.

The latest local evidence remains `NO_GO`; see
[the research gate](reports/xauusd_research_gate.md).

The current implementation includes a reproducible [Skfolio walk-forward
report](reports/xauusd_skfolio_walkforward.md) and a [Nautilus replay
readiness check](reports/xauusd_nautilus_readiness.md). The latter blocks
conversion of the Yahoo mid-price snapshot into executable bid/ask events.

## Framework assessment

| Project | Fit for this project | Decision |
| --- | --- | --- |
| [Kronos](https://github.com/shiyu-coder/Kronos) | Probabilistic OHLCV forecaster. Its README requires OHLC/V input and offers fine-tuning, but contains no XAUUSD-specific validation. | Optional **offline challenger model** only. Compare calibrated forecasts with simple baselines; never route a forecast directly to execution. |
| [Freqtrade](https://github.com/freqtrade/freqtrade) | Crypto bot using exchange/CCXT conventions. Its documented `XAU/USDT:USDT` example is a tokenised-crypto market, not broker XAUUSD; the project is GPL-3.0. | Do not integrate into the XAUUSD broker path or copy its GPL code. Its look-ahead analysis is a useful design reference. |
| [skfolio](https://github.com/skfolio/skfolio) | BSD-3 library for walk-forward validation, CVaR and portfolio/risk modelling. | Use as an optional research and risk component once a multi-instrument futures universe exists. A one-asset bot gets no diversification benefit from portfolio optimisation. |
| [NautilusTrader](https://github.com/nautechsystems/nautilus_trader) | Event-driven, deterministic multi-asset research/simulation engine with high-precision price handling; LGPL-3.0. | Chosen migration target for research-grade simulation. The public integration list does not show a MetaTrader adapter, so an adapter requires verified broker data/API support before it is written. |
| [Hummingbot](https://github.com/hummingbot/hummingbot) | Exchange/DEX market-making and crypto-perpetual framework. Repository search finds no XAUUSD connector. | Do not integrate for broker XAUUSD. It is relevant only if the scope changes to a supported crypto gold token, which is a different instrument and risk profile. |

## Target architecture

```text
Broker-quality XAUUSD bid/ask + contract metadata
              |
              v
Data-quality gate -> canonical event store -> NautilusTrader simulation
              |                                  |
              |                                  +-> benchmark / strategy challengers
              |                                      - simple trend baseline
              |                                      - Kronos forecast, calibrated
              v
Walk-forward + purged validation + cost stress + bootstrap
              |
              v
Research gate (NO_GO unless every threshold passes)
              |
              +-> only then: paper/replay evaluation, never direct promotion
```

## Required evidence before a strategy may leave research

1. At least five years of broker-quality XAUUSD bid/ask data, including
   rollover, spread widening, outages and news regimes.
2. A frozen final holdout; parameter tuning occurs only in the preceding
   walk-forward folds.
3. Positive results after spread, slippage, commissions, gaps and latency under
   base **and** stressed assumptions.
4. A sufficient number of independent trades, stable chronological folds and
   acceptable bootstrap tail drawdown.
5. An implementation-equivalence test: the event-driven simulation and the
   execution adapter must produce identical decisions on a recorded replay.

Until then the correct operational state is analysis-only.
