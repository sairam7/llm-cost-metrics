from sqlalchemy import Column, Integer, String, Float, DateTime, JSON
from sqlalchemy.sql import func
from database import Base


class LLMUsage(Base):
    __tablename__ = "llm_usage"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime(timezone=True), server_default=func.now(), index=True)
    provider = Column(String, index=True)  # openai, anthropic, google, etc.
    model = Column(String, index=True)     # gpt-4o, claude-3-5-sonnet, gemini-pro, etc.
    input_tokens = Column(Integer, default=0)
    output_tokens = Column(Integer, default=0)
    total_tokens = Column(Integer, default=0)
    cost_usd = Column(Float, default=0.0)
    latency_ms = Column(Integer, nullable=True)
    request_id = Column(String, nullable=True, index=True)
    user = Column(String, nullable=True, index=True)
    tags = Column(JSON(none_as_null=True), nullable=True)
