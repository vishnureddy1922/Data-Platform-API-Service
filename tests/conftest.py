import os

# Configure before the app is imported: in-memory SQLite, no Redis, no rate limits.
os.environ.update(
    {
        "ENVIRONMENT": "test",
        "DATABASE_URL": "sqlite+pysqlite:///:memory:",
        "REDIS_URL": "",
        "RATE_LIMIT_ENABLED": "false",
        "JWT_SECRET": "test-secret-not-for-prod",
        "BCRYPT_ROUNDS": "4",
    }
)

from datetime import date, timedelta  # noqa: E402
from decimal import Decimal  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.security import hash_password  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.db.session import SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Customer, DailySales, Order, Role, User  # noqa: E402

PASSWORDS = {Role.ADMIN: "Admin!2345678", Role.ANALYST: "Analyst!234567", Role.VIEWER: "Viewer!2345678"}


@pytest.fixture()
def db():
    Base.metadata.create_all(engine)
    session = SessionLocal()
    for role, password in PASSWORDS.items():
        session.add(
            User(
                email=f"{role.value}@example.com",
                full_name=role.value.title(),
                role=role.value,
                hashed_password=hash_password(password),
            )
        )
    today = date.today()
    session.add_all(
        [
            Customer(
                customer_id="C1",
                email="jane.doe@example.com",
                full_name="Jane Doe",
                city="Austin",
                country="US",
                tier="gold",
            ),
            Customer(
                customer_id="C2",
                email="raj.patel@example.com",
                full_name="Raj Patel",
                city="Pune",
                country="IN",
                tier="silver",
            ),
            Customer(
                customer_id="C3",
                email="li.chen@example.com",
                full_name="Li Chen",
                city="Toronto",
                country="CA",
                tier="gold",
            ),
        ]
    )
    session.add_all(
        [
            Order(
                order_id="O1",
                customer_id="C1",
                order_date=today,
                status="completed",
                items=2,
                total_amount=Decimal("40.00"),
            ),
            Order(
                order_id="O2",
                customer_id="C1",
                order_date=today - timedelta(days=3),
                status="completed",
                items=1,
                total_amount=Decimal("15.50"),
            ),
        ]
    )
    session.add_all(
        [
            DailySales(
                event_date=today,
                country="US",
                orders=10,
                revenue=Decimal("500.00"),
                units=14,
                customers=9,
                avg_order_value=Decimal("50.00"),
            ),
            DailySales(
                event_date=today,
                country="IN",
                orders=5,
                revenue=Decimal("100.00"),
                units=6,
                customers=5,
                avg_order_value=Decimal("20.00"),
            ),
            DailySales(
                event_date=today - timedelta(days=1),
                country="US",
                orders=4,
                revenue=Decimal("200.00"),
                units=4,
                customers=4,
                avg_order_value=Decimal("50.00"),
            ),
        ]
    )
    session.commit()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture()
def client(db):
    with TestClient(app) as c:
        yield c


def login(client, role: Role) -> dict:
    resp = client.post(
        "/api/v1/auth/token", data={"username": f"{role.value}@example.com", "password": PASSWORDS[role]}
    )
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture()
def admin_headers(client):
    return login(client, Role.ADMIN)


@pytest.fixture()
def analyst_headers(client):
    return login(client, Role.ANALYST)


@pytest.fixture()
def viewer_headers(client):
    return login(client, Role.VIEWER)
