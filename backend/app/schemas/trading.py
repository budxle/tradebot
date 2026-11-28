from datetime import datetime
from typing import Optional
from enum import Enum
from pydantic import BaseModel


class BotMode(str, Enum):
    analysis = "analysis"
    semi_automatic = "semi_automatic"
    automatic = "automatic"

class SignalResponse(BaseModel):
    id: int
    timestamp: datetime
    symbol: str
    direction: str
    trend_1h: Optional[str] = None
    trend_15m: Optional[str] = None
    entry_price: Optional[float] = None
    stop_loss: Optional[float] = None
    take_profit: Optional[float] = None
    risk_reward: Optional[float] = None
    setup_quality: Optional[str] = None
    reason: str
    status: str

    class Config:
        from_attributes = True

class TradeResponse(BaseModel):
    id: int
    ticket: Optional[int] = None
    timestamp: datetime
    symbol: str
    order_type: str
    volume: float
    open_price: float
    stop_loss: float
    take_profit: float
    close_price: Optional[float] = None
    profit: float
    status: str

    class Config:
        from_attributes = True

class BotStateUpdate(BaseModel):
    mode: Optional[BotMode] = None
    is_running: Optional[bool] = None
    emergency_stop: Optional[bool] = None

class BotStateResponse(BaseModel):
    mode: str
    is_running: bool
    emergency_stop: bool
    mt5_connected: bool
    updated_at: datetime
    automation_ready: bool = False
    automation_reason: Optional[str] = None
    last_error: Optional[str] = None

    class Config:
        from_attributes = True
