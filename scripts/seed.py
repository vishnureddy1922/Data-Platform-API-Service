"""Seed demo users and synthetic warehouse data.

    python -m scripts.seed               # idempotent: skips if data exists
    python -m scripts.seed --reset       # wipe and reseed

Demo users (change these passwords anywhere that is not your laptop):
    admin@example.com    / SEED_ADMIN_PASSWORD   (default: Admin!2345678)
    analyst@example.com  / SEED_ANALYST_PASSWORD (default: Analyst!234567)
    viewer@example.com   / SEED_VIEWER_PASSWORD  (default: Viewer!2345678)
"""

from __future__ import annotations

import argparse
import os
import random
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import delete, select

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import Customer, DailySales, Order, Role, User

FIRST = ["Ava", "Liam", "Noah", "Emma", "Mia", "Ethan", "Priya", "Arjun", "Wei", "Sofia", "Lucas", "Zara"]
LAST = ["Smith", "Reddy", "Garcia", "Chen", "Patel", "Brown", "Kim", "Lopez", "Nguyen", "Khan", "Davis"]
CITIES = {
    "US": ["Austin", "Denver", "Norfolk"],
    "CA": ["Toronto", "Calgary"],
    "GB": ["London", "Leeds"],
    "DE": ["Berlin", "Munich"],
    "IN": ["Hyderabad", "Pune"],
    "AU": ["Sydney", "Perth"],
}
TIERS = ["bronze", "silver", "gold", "platinum"]


def seed_users(db) -> None:
    users = [
        ("admin@example.com", "Admin User", Role.ADMIN, os.getenv("SEED_ADMIN_PASSWORD", "Admin!2345678")),
        ("analyst@example.com", "Analyst User", Role.ANALYST, os.getenv("SEED_ANALYST_PASSWORD", "Analyst!234567")),
        ("viewer@example.com", "Viewer User", Role.VIEWER, os.getenv("SEED_VIEWER_PASSWORD", "Viewer!2345678")),
    ]
    for email, name, role, password in users:
        if not db.scalar(select(User).where(User.email == email)):
            db.add(User(email=email, full_name=name, role=role.value, hashed_password=hash_password(password)))


def seed_warehouse(db, n_customers: int, n_orders: int, days: int, rng: random.Random) -> None:
    customers = []
    for i in range(1, n_customers + 1):
        country = rng.choice(list(CITIES))
        first, last = rng.choice(FIRST), rng.choice(LAST)
        customers.append(
            Customer(
                customer_id=f"C{i:06d}",
                email=f"{first.lower()}.{last.lower()}{i}@example.com",
                full_name=f"{first} {last}",
                city=rng.choice(CITIES[country]),
                country=country,
                tier=rng.choices(TIERS, weights=[50, 30, 15, 5])[0],
            )
        )
    db.add_all(customers)

    today = date.today()
    agg: dict[tuple[date, str], dict] = defaultdict(
        lambda: {"orders": 0, "revenue": Decimal(0), "units": 0, "cust": set()}
    )
    orders = []
    for i in range(1, n_orders + 1):
        c = rng.choice(customers)
        d = today - timedelta(days=rng.randint(0, days - 1))
        items = rng.randint(1, 5)
        amount = Decimal(str(round(rng.uniform(8, 220) * items, 2)))
        status = rng.choices(["completed", "shipped", "cancelled"], weights=[80, 15, 5])[0]
        orders.append(
            Order(
                order_id=f"O{i:08d}",
                customer_id=c.customer_id,
                order_date=d,
                status=status,
                items=items,
                total_amount=amount,
            )
        )
        if status != "cancelled":
            bucket = agg[(d, c.country)]
            bucket["orders"] += 1
            bucket["revenue"] += amount
            bucket["units"] += items
            bucket["cust"].add(c.customer_id)
    db.add_all(orders)

    db.add_all(
        DailySales(
            event_date=d,
            country=country,
            orders=v["orders"],
            revenue=v["revenue"],
            units=v["units"],
            customers=len(v["cust"]),
            avg_order_value=(v["revenue"] / v["orders"]).quantize(Decimal("0.01")),
        )
        for (d, country), v in agg.items()
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reset", action="store_true")
    parser.add_argument("--customers", type=int, default=500)
    parser.add_argument("--orders", type=int, default=6000)
    parser.add_argument("--days", type=int, default=120)
    args = parser.parse_args()

    with SessionLocal() as db:
        if args.reset:
            for model in (DailySales, Order, Customer):
                db.execute(delete(model))
            db.commit()
        seed_users(db)
        if db.scalar(select(Customer).limit(1)) is None:
            seed_warehouse(db, args.customers, args.orders, args.days, random.Random(42))
        db.commit()
    print("seed complete")


if __name__ == "__main__":
    main()
