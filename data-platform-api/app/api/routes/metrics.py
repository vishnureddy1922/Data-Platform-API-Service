"""Aggregated business metrics. Readable by every role and cached in Redis."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import AnyRole
from app.db.session import get_db
from app.models import DailySales, User
from app.schemas import CountryRevenue, DailySalesOut, SalesSummary
from app.services.cache import cache

router = APIRouter(prefix="/metrics", tags=["metrics"])
MAX_RANGE_DAYS = 366


def _resolve_range(start: date | None, end: date | None) -> tuple[date, date]:
    end = end or date.today()
    start = start or end - timedelta(days=29)
    if start > end:
        raise HTTPException(status_code=422, detail="start must be on or before end")
    if (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(status_code=422, detail=f"date range cannot exceed {MAX_RANGE_DAYS} days")
    return start, end


@router.get("/daily-sales", response_model=list[DailySalesOut])
def daily_sales(
    start: date | None = None,
    end: date | None = None,
    country: str | None = Query(None, min_length=2, max_length=2),
    db: Session = Depends(get_db),
    _: User = Depends(AnyRole),
):
    start, end = _resolve_range(start, end)
    key = f"daily_sales:{start}:{end}:{(country or 'ALL').upper()}"
    if (cached := cache.get_json(key)) is not None:
        return cached

    stmt = select(DailySales).where(DailySales.event_date.between(start, end))
    if country:
        stmt = stmt.where(DailySales.country == country.upper())
    rows = db.scalars(stmt.order_by(DailySales.event_date, DailySales.country)).all()

    data = [DailySalesOut.model_validate(r).model_dump(mode="json") for r in rows]
    cache.set_json(key, data)
    return data


@router.get("/summary", response_model=SalesSummary)
def summary(
    start: date | None = None,
    end: date | None = None,
    top: int = Query(5, ge=1, le=20),
    db: Session = Depends(get_db),
    _: User = Depends(AnyRole),
):
    start, end = _resolve_range(start, end)
    key = f"daily_sales:summary:{start}:{end}:{top}"
    if (cached := cache.get_json(key)) is not None:
        return cached

    in_range = DailySales.event_date.between(start, end)
    orders, revenue = db.execute(
        select(func.coalesce(func.sum(DailySales.orders), 0), func.coalesce(func.sum(DailySales.revenue), 0)).where(
            in_range
        )
    ).one()

    country_rows = db.execute(
        select(DailySales.country, func.sum(DailySales.revenue).label("revenue"))
        .where(in_range)
        .group_by(DailySales.country)
        .order_by(func.sum(DailySales.revenue).desc())
        .limit(top)
    ).all()

    revenue = Decimal(str(revenue)).quantize(Decimal("0.01"))
    result = SalesSummary(
        start=start,
        end=end,
        orders=int(orders),
        revenue=revenue,
        avg_order_value=(revenue / orders).quantize(Decimal("0.01")) if orders else Decimal("0.00"),
        top_countries=[
            CountryRevenue(country=c, revenue=Decimal(str(r)).quantize(Decimal("0.01"))) for c, r in country_rows
        ],
    ).model_dump(mode="json")
    cache.set_json(key, result)
    return result
