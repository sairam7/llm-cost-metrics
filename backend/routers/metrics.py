from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from datetime import datetime
from typing import Optional

from database import get_db
from models import LLMUsage
from schemas import UsageCreate, UsageRead, SummaryStats, ModelBreakdown, DailyUsage, UserModelRow

router = APIRouter(prefix="/metrics", tags=["metrics"])


@router.post("/", response_model=UsageRead, status_code=201)
def log_usage(payload: UsageCreate, db: Session = Depends(get_db)):
    record = LLMUsage(
        **payload.model_dump(),
        total_tokens=payload.input_tokens + payload.output_tokens,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


@router.get("/", response_model=list[UsageRead])
def list_usage(
    provider: Optional[str] = None,
    model: Optional[str] = None,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    limit: int = Query(100, le=1000),
    db: Session = Depends(get_db),
):
    q = db.query(LLMUsage)
    if provider:
        q = q.filter(LLMUsage.provider == provider)
    if model:
        q = q.filter(LLMUsage.model == model)
    if start:
        q = q.filter(LLMUsage.timestamp >= start)
    if end:
        q = q.filter(LLMUsage.timestamp <= end)
    return q.order_by(LLMUsage.timestamp.desc()).limit(limit).all()


@router.get("/summary", response_model=SummaryStats)
def summary(
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    q = db.query(LLMUsage)
    if start:
        q = q.filter(LLMUsage.timestamp >= start)
    if end:
        q = q.filter(LLMUsage.timestamp <= end)

    row = q.with_entities(
        func.coalesce(func.sum(LLMUsage.cost_usd), 0).label("total_cost_usd"),
        func.count(LLMUsage.id).label("total_requests"),
        func.coalesce(func.sum(LLMUsage.input_tokens), 0).label("total_input_tokens"),
        func.coalesce(func.sum(LLMUsage.output_tokens), 0).label("total_output_tokens"),
        func.avg(LLMUsage.latency_ms).label("avg_latency_ms"),
    ).one()

    return SummaryStats(
        total_cost_usd=row.total_cost_usd,
        total_requests=row.total_requests,
        total_input_tokens=row.total_input_tokens,
        total_output_tokens=row.total_output_tokens,
        avg_latency_ms=round(row.avg_latency_ms, 1) if row.avg_latency_ms else None,
    )


@router.get("/by-model", response_model=list[ModelBreakdown])
def by_model(
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    q = db.query(LLMUsage)
    if start:
        q = q.filter(LLMUsage.timestamp >= start)
    if end:
        q = q.filter(LLMUsage.timestamp <= end)

    rows = (
        q.with_entities(
            LLMUsage.provider,
            LLMUsage.model,
            func.count(LLMUsage.id).label("requests"),
            func.sum(LLMUsage.cost_usd).label("total_cost_usd"),
            func.sum(LLMUsage.total_tokens).label("total_tokens"),
        )
        .group_by(LLMUsage.provider, LLMUsage.model)
        .order_by(func.sum(LLMUsage.cost_usd).desc())
        .all()
    )

    return [
        ModelBreakdown(
            provider=r.provider,
            model=r.model,
            requests=r.requests,
            total_cost_usd=round(r.total_cost_usd or 0, 6),
            total_tokens=r.total_tokens or 0,
        )
        for r in rows
    ]


@router.get("/daily", response_model=list[DailyUsage])
def daily(
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    q = db.query(LLMUsage)
    if start:
        q = q.filter(LLMUsage.timestamp >= start)
    if end:
        q = q.filter(LLMUsage.timestamp <= end)

    rows = (
        q.with_entities(
            func.date(LLMUsage.timestamp).label("date"),
            func.sum(LLMUsage.cost_usd).label("total_cost_usd"),
            func.count(LLMUsage.id).label("total_requests"),
            func.sum(LLMUsage.total_tokens).label("total_tokens"),
        )
        .group_by(func.date(LLMUsage.timestamp))
        .order_by(func.date(LLMUsage.timestamp))
        .all()
    )

    return [
        DailyUsage(
            date=str(r.date),
            total_cost_usd=round(r.total_cost_usd or 0, 6),
            total_requests=r.total_requests,
            total_tokens=r.total_tokens or 0,
        )
        for r in rows
    ]


@router.get("/users", response_model=list[str])
def list_users(db: Session = Depends(get_db)):
    rows = (
        db.query(LLMUsage.user)
        .filter(LLMUsage.user.isnot(None))
        .distinct()
        .order_by(LLMUsage.user)
        .all()
    )
    return [r.user for r in rows]


@router.get("/table", response_model=list[UserModelRow])
def table(
    user: Optional[str] = None,
    model: Optional[str] = None,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
    db: Session = Depends(get_db),
):
    q = db.query(LLMUsage)
    if model:
        q = q.filter(LLMUsage.model == model)
    if start:
        q = q.filter(LLMUsage.timestamp >= start)
    if end:
        q = q.filter(LLMUsage.timestamp <= end)

    if user:
        q = q.filter(LLMUsage.user == user)
    else:
        # restrict to top 10 users by cost within the current filters
        top_users = (
            q.with_entities(LLMUsage.user, func.sum(LLMUsage.cost_usd).label("c"))
            .filter(LLMUsage.user.isnot(None))
            .group_by(LLMUsage.user)
            .order_by(func.sum(LLMUsage.cost_usd).desc())
            .limit(10)
            .all()
        )
        top_user_names = [r.user for r in top_users]
        q = q.filter(LLMUsage.user.in_(top_user_names))

    rows = (
        q.with_entities(
            LLMUsage.user,
            LLMUsage.provider,
            LLMUsage.model,
            func.count(LLMUsage.id).label("requests"),
            func.sum(LLMUsage.cost_usd).label("total_cost_usd"),
            func.sum(LLMUsage.input_tokens).label("total_input_tokens"),
            func.sum(LLMUsage.output_tokens).label("total_output_tokens"),
            func.sum(LLMUsage.total_tokens).label("total_tokens"),
        )
        .group_by(LLMUsage.user, LLMUsage.provider, LLMUsage.model)
        .order_by(func.sum(LLMUsage.cost_usd).desc())
        .all()
    )

    return [
        UserModelRow(
            user=r.user,
            provider=r.provider,
            model=r.model,
            requests=r.requests,
            total_cost_usd=round(r.total_cost_usd or 0, 6),
            total_input_tokens=r.total_input_tokens or 0,
            total_output_tokens=r.total_output_tokens or 0,
            total_tokens=r.total_tokens or 0,
        )
        for r in rows
    ]
