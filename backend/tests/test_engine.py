import pytest
from fastapi.testclient import TestClient
from backend.main import app
from backend.app.market_data.engine import market_data_engine
from backend.app.technical_analysis.engine import technical_engine
from backend.app.risk_manager.engine import risk_manager
from backend.app.backtesting.engine import backtest_engine

client = TestClient(app)

def test_root():
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"

def test_market_live():
    response = client.get("/api/v1/market/live")
    assert response.status_code == 200
    data = response.json()
    assert "tick" in data
    assert "account" in data

def test_risk_manager_lot_size():
    lots = risk_manager.calculate_lot_size(
        account_equity=10000.0,
        entry_price=2650.0,
        stop_loss=2640.0
    )
    assert lots > 0.0

def test_backtest_engine():
    df = market_data_engine.get_historical_candles("1H", count=300)
    result = backtest_engine.run_backtest(df)
    assert "net_profit" in result
    assert "win_rate" in result
