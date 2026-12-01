"""Request / response models (Pydantic v2)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import Role

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=10, max_length=128)
    role: Role = Role.VIEWER


class CustomerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    customer_id: str
    full_name: str
    email: str
    city: str
    country: str
    tier: str


class OrderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    order_id: str
    customer_id: str
    order_date: date
    status: str
    items: int
    total_amount: Decimal


class DailySalesOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    event_date: date
    country: str
    orders: int
    revenue: Decimal
    units: int
    customers: int
    avg_order_value: Decimal


class CountryRevenue(BaseModel):
    country: str
    revenue: Decimal


class SalesSummary(BaseModel):
    start: date
    end: date
    orders: int
    revenue: Decimal
    avg_order_value: Decimal
    top_countries: list[CountryRevenue]
