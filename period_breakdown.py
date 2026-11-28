import json
from datetime import datetime
from backend.app.backtesting.engine import BacktestEngine

with open('data/gold_hourly_yahoo.json') as f:
    data = json.load(f)

result = data['chart']['result'][0]
timestamps = result['timestamp']
quote = result['indicators']['quote'][0]
opens, highs, lows, closes = quote['open'], quote['high'], quote['low'], quote['close']

candles = []
for i in range(len(timestamps)):
    if None in (opens[i], highs[i], lows[i], closes[i]):
        continue
    candles.append({
        'time': datetime.fromtimestamp(timestamps[i]).isoformat(),
        'open': round(float(opens[i]), 2),
        'high': round(float(highs[i]), 2),
        'low': round(float(lows[i]), 2),
        'close': round(float(closes[i]), 2),
        'tick_volume': 1000
    })

engine = BacktestEngine(initial_capital=10000.0, spread_pips=0.30, risk_per_trade_pct=0.5)

periods = [
    ('2024 H2 (Lug - Dic 2024)', '2024-07-01', '2024-12-31'),
    ('2025 H1 (Gen - Giu 2025)', '2025-01-01', '2025-06-30'),
    ('2025 H2 (Lug - Dic 2025)', '2025-07-01', '2025-12-31'),
    ('2026 YTD (Gen - Nov 2026)', '2026-01-01', '2026-12-31'),
]

print(f"=== BREAKDOWN PERIODO PER PERIODO SU {len(candles)} CANDELE 1H ===")
for name, start, end in periods:
    sub = [c for c in candles if start <= c['time'][:10] <= end]
    if len(sub) < 60:
        continue
    r = engine.run_backtest(sub)
    print(f"\n{name}:")
    print(f"  Prezzo: ${sub[0]['close']} -> ${sub[-1]['close']}")
    print(f"  Trade: {r['total_trades']} (Vinti: {r['winning_trades']} | Persi: {r['losing_trades']})")
    print(f"  Win Rate: {r['win_rate']}%, Profit Factor: {r['profit_factor']}")
    print(f"  Net P&L: ${r['net_profit']} ({r['return_pct']}%), Max DD: {r['max_drawdown_pct']}%, Max Consec Loss: {r['max_consecutive_losses']}")
