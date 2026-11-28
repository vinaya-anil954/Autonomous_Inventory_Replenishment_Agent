"""
tests/conftest.py  —  shared
================================
Supports two testing styles used across the project:

  SYNC  (test_auth.py, test_suppliers.py, test_policies.py, test_safe_stock.py)
  -----------------------------------------------------------------------
  Fixtures:  client (TestClient)
  DB:        SQLite in-memory, sync Session
  Auth:      tests call /auth/signup + /auth/login themselves

  ASYNC (test_notifications.py, test_orders.py, test_agent.py)
  -----------------------------------------------------------------------
  Fixtures:  async_client (httpx.AsyncClient), db_session (AsyncSession)
             employee_token, admin_token, super_admin_token, supplier_token
  DB:        SQLite in-memory, async Session (aiosqlite)
  Auth:      tokens minted directly via create_access_token — no HTTP round-trip

Install extras if not already present:
  pip install pytest pytest-asyncio httpx aiosqlite
"""

from __future__ import annotations

import asyncio
import uuid
from typing import AsyncGenerator, Generator

import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import create_access_token, hash_password
from app.database import get_db
from app.main import app
from app.models.base import Base
from app.models.user import User, UserRole

# ---------------------------------------------------------------------------
# pytest-asyncio config
# ---------------------------------------------------------------------------
# Tells pytest-asyncio to treat every async test as asyncio automatically.
# Without this every async test needs @pytest.mark.asyncio decorator.

pytest_plugins = ("pytest_asyncio",)


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "asyncio: mark test as async"
    )


# ===========================================================================
# SYNC FIXTURES  (used by test_auth, test_suppliers, test_policies, etc.)
# ===========================================================================

SYNC_DATABASE_URL = "sqlite:///./test_sync.db"

sync_engine = create_engine(
    SYNC_DATABASE_URL,
    connect_args={"check_same_thread": False},
)

# FK constraints are intentionally left OFF for SQLite tests.
# Our models have deep FK chains (notification → agent_run → user,
# sku_master → product, etc.) that would require creating many parent
# rows just to test unrelated logic. PostgreSQL enforces FKs in
# production; SQLite is used here only for speed and isolation.


SyncTestingSession = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=sync_engine,
)


@pytest.fixture(scope="function")
def db() -> Generator[Session, None, None]:
    """Fresh SQLite DB for every sync test."""
    Base.metadata.create_all(bind=sync_engine)
    session = SyncTestingSession()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=sync_engine)


@pytest.fixture(scope="function")
def client(db: Session) -> Generator[TestClient, None, None]:
    """Sync TestClient wired to the test DB."""
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ===========================================================================
# ASYNC FIXTURES  (used by test_notifications, test_orders)
# ===========================================================================

ASYNC_DATABASE_URL = "sqlite+aiosqlite:///./test_async.db"

async_engine = create_async_engine(
    ASYNC_DATABASE_URL,
    connect_args={"check_same_thread": False},
)

AsyncTestingSession = async_sessionmaker(
    bind=async_engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
    class_=AsyncSession,
)


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Fresh async SQLite DB for every async test."""
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncTestingSession() as session:
        yield session

    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture(scope="function")
async def async_client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Async HTTPX client wired to the async test DB."""
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Token helper — mints JWTs directly without hitting HTTP endpoints.
# Mirrors exactly what auth_service does after a successful login.
# ---------------------------------------------------------------------------

def _make_token(role: UserRole) -> str:
    """Create a valid access token for a fake user with the given role."""
    fake_user_id = uuid.uuid4()
    fake_email = f"{role.value.lower()}@test.internal"
    # create_access_token expects user_id, role string, email
    return create_access_token(
        user_id=str(fake_user_id),
        role=role.value,
        email=fake_email,
    )


@pytest.fixture(scope="function")
def employee_token() -> str:
    return _make_token(UserRole.EMPLOYEE)


@pytest.fixture(scope="function")
def admin_token() -> str:
    return _make_token(UserRole.ADMIN)


@pytest.fixture(scope="function")
def super_admin_token() -> str:
    return _make_token(UserRole.SUPER_ADMIN)


@pytest.fixture(scope="function")
def supplier_token() -> str:
    return _make_token(UserRole.SUPPLIER)


@pytest.fixture
def sample_supplier(db: Session):
    from app.models.supplier import Supplier

    supplier = Supplier(
        supplier_id=uuid.uuid4(),
        name="Test Supplier Co.",
        contact_email="supplier@test.com",
        phone="9999999999",
        address="123 Test St",
        primary_contact_name="John Test",
        lead_time_days=7,
    )
    db.add(supplier)
    db.commit()
    db.refresh(supplier)
    return supplier


@pytest.fixture
def sample_product(db: Session, sample_supplier):
    from app.models.inventory import Inventory
    from app.models.product import Product
    from app.models.sku_master import SKUMaster

    product = Product(
        product_id=uuid.uuid4(),
        code="Basmati Rice 5kg",
        category="GROCERY",
        supplier_id=sample_supplier.supplier_id,
        is_active=True,
    )
    db.add(product)
    db.flush()

    sku = SKUMaster(
        sku_id=uuid.uuid4(),
        product_id=product.product_id,
        sku_code="GRC-1001",
        unit_price=12.50,
        unit_of_measure="KG",
    )
    db.add(sku)
    db.flush()

    inventory = Inventory(
        inventory_id=uuid.uuid4(),
        sku_id=sku.sku_id,
        current_stock=200,
        system_safe_stock=50,
        company_override_safe_stock=None,
        override_active=False,
        pending_order_qty=0,
    )
    db.add(inventory)
    db.commit()
    return {"product": product, "sku": sku, "inventory": inventory}