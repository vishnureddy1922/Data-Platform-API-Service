from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import AnalystOrAdmin
from app.db.session import get_db
from app.models import Customer, Order, Role, User
from app.schemas import CustomerOut, OrderOut, Page
from app.services.masking import mask_email

router = APIRouter(prefix="/customers", tags=["customers"])


def to_out(customer: Customer, user: User) -> CustomerOut:
    out = CustomerOut.model_validate(customer)
    if user.role != Role.ADMIN:
        out.email = mask_email(out.email)
    return out


@router.get("", response_model=Page[CustomerOut])
def list_customers(
    country: str | None = Query(None, min_length=2, max_length=2, description="ISO country code"),
    tier: str | None = Query(None, pattern="^(bronze|silver|gold|platinum)$"),
    q: str | None = Query(None, min_length=2, max_length=100, description="Search by name"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    user: User = Depends(AnalystOrAdmin),
) -> Page[CustomerOut]:
    stmt = select(Customer)
    if country:
        stmt = stmt.where(Customer.country == country.upper())
    if tier:
        stmt = stmt.where(Customer.tier == tier)
    if q:
        stmt = stmt.where(Customer.full_name.ilike(f"%{q}%"))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Customer.customer_id).limit(limit).offset(offset)).all()
    return Page(items=[to_out(c, user) for c in rows], total=total, limit=limit, offset=offset)


@router.get("/{customer_id}", response_model=CustomerOut)
def get_customer(customer_id: str, db: Session = Depends(get_db), user: User = Depends(AnalystOrAdmin)) -> CustomerOut:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    return to_out(customer, user)


@router.get("/{customer_id}/orders", response_model=Page[OrderOut])
def customer_orders(
    customer_id: str,
    start: date | None = None,
    end: date | None = None,
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(AnalystOrAdmin),
) -> Page[OrderOut]:
    if db.get(Customer, customer_id) is None:
        raise HTTPException(status_code=404, detail="Customer not found")

    stmt = select(Order).where(Order.customer_id == customer_id)
    if start:
        stmt = stmt.where(Order.order_date >= start)
    if end:
        stmt = stmt.where(Order.order_date <= end)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(Order.order_date.desc()).limit(limit).offset(offset)).all()
    return Page(items=[OrderOut.model_validate(o) for o in rows], total=total, limit=limit, offset=offset)
