# NautilusTrader XAU/USD replay readiness

**Status: `BLOCKED`**

This is an offline-simulation readiness check, never a live-trading permission.

- Installed NautilusTrader version: `1.231.0`
- Missing bid/ask fields: ask_close, ask_high, ask_low, ask_open, bid_close, bid_high, bid_low, bid_open
- Missing contract fields: lot_size, price_increment, quote_currency, size_increment, symbol, trading_hours_utc

## Blockers

- broker bid/ask OHLC replay data is incomplete
- broker XAUUSD contract metadata is incomplete
