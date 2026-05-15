from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class AnalysisRequest(BaseModel):
    symbol: str
    use_fast_model: bool = False

class AnalysisResponse(BaseModel):
    symbol: str
    analysis: str
    sentiment: str
    signal: str
    confidence: float
    model_used: str
    duration_ms: int

class WatchlistItem(BaseModel):
    id: Optional[int] = None
    symbol: str
    name: Optional[str] = None
    added_at: Optional[datetime] = None

class SignalResponse(BaseModel):
    id: int
    symbol: str
    signal: str
    confidence: float
    created_at: datetime
