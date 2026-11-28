from pydantic import BaseModel, Field
from typing import List, Optional, Tuple

class MacroSentimentSchema(BaseModel):
    sentiment_score: int = Field(..., ge=-10, le=10)
    dxy_correlation: str
    key_catalysts: List[str]
    high_impact_news_in_2h: bool
    summary: str

class TechnicalAnalysisSchema(BaseModel):
    trend_h4: str
    trend_m15: str
    setup_direction: str # "LONG" | "SHORT" | "NONE"
    entry_zone: Tuple[float, float]
    technical_sl: float
    tp1: float
    tp2: float
    atr_value: float

class RiskManagerSchema(BaseModel):
    approved: bool
    rejection_reason: Optional[str] = None
    calculated_lots: float
    risk_amount_usd: float
    rr_ratio: float
    adjusted_sl: float
