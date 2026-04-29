from pydantic import BaseModel, Field
from datetime import datetime
from typing import Any


class UsageCreate(BaseModel):
    provider: str
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    cost_usd: float = 0.0
    latency_ms: int | None = None
    request_id: str | None = None
    user: str | None = None
    tags: dict[str, Any] | None = None


class UsageRead(UsageCreate):
    id: int
    timestamp: datetime
    total_tokens: int

    class Config:
        from_attributes = True


class SummaryStats(BaseModel):
    total_cost_usd: float
    total_requests: int
    total_input_tokens: int
    total_output_tokens: int
    avg_latency_ms: float | None


class ModelBreakdown(BaseModel):
    provider: str
    model: str
    requests: int
    total_cost_usd: float
    total_tokens: int


class DailyUsage(BaseModel):
    date: str
    total_cost_usd: float
    total_requests: int
    total_tokens: int


class UserModelRow(BaseModel):
    user: str | None
    provider: str
    model: str
    requests: int
    total_cost_usd: float
    total_input_tokens: int
    total_output_tokens: int
    total_tokens: int
