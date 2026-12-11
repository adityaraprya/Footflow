import os
from datetime import datetime, timezone
from uuid import uuid4

os.environ.setdefault("JWT_SECRET_KEY", "test-only-secret-key-that-is-long-enough-123456")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import get_db
from app.main import app
from app.models import Base, Buyer, Order, OrderItem, OrderStatus, User, UserRole
from app.security import create_access_token, hash_password


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def make_user(db_session):
    def factory(role: UserRole, email: str | None = None):
        user = User(
            email=email or f"{role.value}-{uuid4().hex[:8]}@example.test",
            full_name=f"Test {role.value}",
            password_hash=hash_password("TestPassword123!"),
            role=role,
            is_active=True,
        )
        db_session.add(user)
        db_session.flush()
        return user
    return factory


@pytest.fixture()
def auth_header():
    def factory(user):
        return {"Authorization": f"Bearer {create_access_token(user.id)}"}
    return factory


@pytest.fixture()
def make_buyer(db_session, make_user):
    def factory(name: str):
        user = make_user(UserRole.buyer, f"{name}@example.test")
        buyer = Buyer(
            user_id=user.id,
            business_name=f"{name.title()} Footwear",
            contact_name=f"{name.title()} Contact",
            email=f"contact-{name}@example.test",
            phone="9876543210",
        )
        db_session.add(buyer)
        db_session.flush()
        return user, buyer
    return factory


@pytest.fixture()
def make_order(db_session):
    def factory(buyer, status=OrderStatus.approved):
        order = Order(
            order_number=f"FF-{uuid4().hex[:10].upper()}",
            buyer_id=buyer.id,
            status=status,
            committed_delivery_date=datetime(2027, 1, 31, tzinfo=timezone.utc) if status != OrderStatus.submitted else None,
            items=[OrderItem(
                description="Test leather shoe",
                quantity_pairs=2,
                size_breakdown_json='{"7": 1, "8": 1}',
            )],
        )
        db_session.add(order)
        db_session.flush()
        return order
    return factory
