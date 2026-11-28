from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, Text
from backend.app.core.database import Base

class SignalModel(Base):
    __tablename__ = "signals"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    symbol = Column(String, default="XAU/USD")
    direction = Column(String, index=True) # BUY, SELL, WAIT
    trend_1h = Column(String)
    trend_15m = Column(String)
    entry_price = Column(Float, nullable=True)
    stop_loss = Column(Float, nullable=True)
    take_profit = Column(Float, nullable=True)
    risk_reward = Column(Float, nullable=True)
    setup_quality = Column(String, nullable=True)
    reason = Column(Text)
    status = Column(String, default="active") # active, invalidated, closed
    signal_key = Column(String, unique=True, index=True, nullable=True)

class TradeModel(Base):
    __tablename__ = "trades"

    id = Column(Integer, primary_key=True, index=True)
    ticket = Column(Integer, unique=True, index=True, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow, index=True)
    symbol = Column(String, default="XAU/USD")
    order_type = Column(String) # BUY, SELL
    volume = Column(Float)
    open_price = Column(Float)
    stop_loss = Column(Float)
    take_profit = Column(Float)
    close_price = Column(Float, nullable=True)
    profit = Column(Float, default=0.0)
    status = Column(String, default="open") # open, closed, cancelled
    signal_key = Column(String, unique=True, index=True, nullable=True)
    closed_at = Column(DateTime, nullable=True)

class BotStateModel(Base):
    __tablename__ = "bot_state"

    id = Column(Integer, primary_key=True, index=True)
    mode = Column(String, default="analysis") # analysis, semi_automatic, automatic
    is_running = Column(Boolean, default=False)
    emergency_stop = Column(Boolean, default=False)
    mt5_connected = Column(Boolean, default=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    starting_equity = Column(Float, nullable=True)
    peak_equity = Column(Float, nullable=True)
    last_heartbeat = Column(DateTime, nullable=True)
    last_error = Column(Text, nullable=True)
