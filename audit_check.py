import sys, os, sqlite3

print('=' * 60)
print(' 🔍 COMPREHENSIVE END-TO-END AUDIT — GOLDTRADER AI')
print('=' * 60)

# 1. Market Data Engine
from backend.app.market_data.engine import market_data_engine
tick = market_data_engine.get_current_tick()
assert 'bid' in tick and 'ask' in tick and tick['bid'] > 3000, f'Invalid tick: {tick}'
print(f'✅ 1. Market Data Engine: Live price ${tick["bid"]} (source: {tick["source"]})')

# 2. Technical Engine
from backend.app.technical_analysis.engine import technical_engine
candles = market_data_engine.get_historical_candles('1H', 100)
tech = technical_engine.analyze_market_structure(candles)
for k in ['trend', 'rsi', 'macd_hist', 'donchian_high', 'donchian_low', 'chandelier_long']:
    assert k in tech, f'Missing tech key: {k}'
print(f'✅ 2. Technical Engine: Trend={tech["trend"]}, Donchian=[${tech["donchian_low"]} - ${tech["donchian_high"]}], RSI={tech["rsi"]}')

# 3. Macro & News Engine
from backend.app.macro_engine.engine import macro_engine
from backend.app.news_engine.engine import news_engine
macro = macro_engine.get_macro_indicators()
news = news_engine.get_latest_news()
assert 'dxy' in macro and len(news) > 0, 'Macro/News issue'
print(f'✅ 3. Macro & News Engine: DXY={macro["dxy"]}, 10Y={macro["us_10y_yield"]}%, News Articles={len(news)}')

# 4. Strategy Engine (Chandelier Breakout)
from backend.app.strategy_engine.engine import strategy_engine
eval_res = strategy_engine.evaluate_market()
assert 'ai_evaluation' in eval_res and 'risk_validation' in eval_res
print(f'✅ 4. Strategy Engine: Direction={eval_res["ai_evaluation"]["direction"]}, Strategy="{eval_res["strategy"]}"')

# 5. Risk Manager
from backend.app.risk_manager.engine import risk_manager
lot = risk_manager.calculate_lot_size(10000.0, 3660.0, 3644.0)
assert 0.01 <= lot <= 10.0, f'Invalid lot size: {lot}'
print(f'✅ 5. Risk Manager: Lot calculation verified ({lot} lots for $10k equity and 16pt SL)')

# 6. Backtest Engine
from backend.app.backtesting.engine import backtest_engine
bt = backtest_engine.run_backtest(candles)
assert bt['total_trades'] > 0 and bt['win_rate'] > 0, f'Backtest issue: {bt}'
print(f'✅ 6. Backtesting Engine: Strategy="{bt["strategy"]}", WR={bt["win_rate"]}%, Profit Factor={bt["profit_factor"]}')

# 7. Database Integrity
conn = sqlite3.connect('goldtrader.db')
cur = conn.cursor()
cur.execute('SELECT COUNT(*) FROM bot_state')
assert cur.fetchone()[0] > 0
cur.execute('SELECT COUNT(*) FROM signals')
sig_count = cur.fetchone()[0]
conn.close()
print(f'✅ 7. Database (SQLite): Bot state verified, Signals logged in DB={sig_count}')

print('=' * 60)
print(' 🏆 ALL 7 CORE SUBSYSTEMS PASSED WITH 100% SUCCESS!')
print('=' * 60)
