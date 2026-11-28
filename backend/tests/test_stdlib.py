import unittest
from backend.app.market_data.engine import market_data_engine
from backend.app.technical_analysis.engine import technical_engine
from backend.app.risk_manager.engine import risk_manager
from backend.app.backtesting.engine import backtest_engine
from backend.app.strategy_engine.engine import strategy_engine
from backend.app.macro_engine.engine import macro_engine
from backend.app.news_engine.engine import news_engine

class TestGoldTraderBackend(unittest.TestCase):

    def test_market_data_engine(self):
        tick = market_data_engine.get_current_tick()
        self.assertIn("bid", tick)
        self.assertIn("ask", tick)
        self.assertGreater(tick["ask"], tick["bid"])

        account = market_data_engine.get_account_info()
        self.assertGreater(account["equity"], 0)

        candles_1h = market_data_engine.get_historical_candles("1H", count=100)
        self.assertEqual(len(candles_1h), 100)
        self.assertIn("close", candles_1h[0])

    def test_technical_analysis(self):
        candles_1h = market_data_engine.get_historical_candles("1H", count=100)
        analysis = technical_engine.analyze_market_structure(candles_1h)
        self.assertIn("trend", analysis)
        self.assertIn("support", analysis)
        self.assertIn("resistance", analysis)

    def test_risk_manager(self):
        lot_size = risk_manager.calculate_lot_size(
            account_equity=10000.0,
            entry_price=2650.0,
            stop_loss=2640.0
        )
        self.assertGreater(lot_size, 0.0)
        self.assertLessEqual(lot_size, 10.0)

    def test_strategy_engine(self):
        evaluation = strategy_engine.evaluate_market()
        self.assertIn("ai_evaluation", evaluation)
        self.assertIn("risk_validation", evaluation)

    def test_backtest_engine(self):
        candles = market_data_engine.get_historical_candles("1H", count=300)
        res = backtest_engine.run_backtest(candles)
        self.assertIn("net_profit", res)
        self.assertIn("win_rate", res)

    def test_macro_and_news(self):
        macro = macro_engine.get_macro_indicators()
        self.assertIn("dxy", macro)

        news = news_engine.get_latest_news()
        self.assertTrue(len(news) > 0)

if __name__ == "__main__":
    unittest.main()
