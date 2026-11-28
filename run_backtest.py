from backend.app.market_data.engine import market_data_engine
from backend.app.backtesting.engine import backtest_engine
import json

df = market_data_engine.get_historical_candles("1H", count=500)
result = backtest_engine.run_backtest(df)
print(json.dumps(result, indent=2))
