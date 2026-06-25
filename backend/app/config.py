# =============================================================================
# tests/conftest.py  —  shared
#
# WHAT IS THIS FILE?
# conftest.py is a special pytest file. Anything you define here is
# automatically available to ALL test files — you don't have to import it.
#
# WHAT IS A FIXTURE?
# A fixture is a function marked with @pytest.fixture.
# When a test function has a parameter with the same name as a fixture,
# pytest automatically calls the fixture and passes the result in.
#
# Example:
#   def test_something(client):   ← pytest sees "client", finds the fixture below,
#                                    calls it, and passes the result to the test
#
# HOW TESTING WORKS IN FASTAPI:
# We use TestClient (from httpx) — it pretends to be a browser/Postman.
# We use a separate in-memory SQLite database so tests never touch your real DB.
# After every test, the DB is wiped clean so tests don't affect each other.
# =============================================================================

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app
from app.database import get_db
from app.models.base import Base

# Use SQLite (file-free, in-memory) for tests — never touches your real PostgreSQL
SQLITE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLITE_URL,
    connect_args={"check_same_thread": False}   # needed for SQLite only
)

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(scope="function")
def db():
    """
    Creates a fresh database for each test function.
    scope="function" means: run setup + teardown for every single test.
    So every test starts with a clean empty database.
    """
    # Create all tables in the test DB
    Base.metadata.create_all(bind=engine)
    session = TestingSessionLocal()
    try:
        yield session       # hand the session to the test
    finally:
        session.close()
        Base.metadata.drop_all(bind=engine)    # wipe all tables after the test


@pytest.fixture(scope="function")
def client(db):
    """
    Creates a TestClient that uses the test database (not real PostgreSQL).
    
    override_dependency tells FastAPI: whenever someone calls Depends(get_db),
    use our test session instead of opening a real DB connection.
    """
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def sample_supplier(db):
    """
    Creates a real supplier row in the test DB so product tests can use it.
    Tests that need a supplier just add 'sample_supplier' as a parameter.
    """
    from app.models.supplier import Supplier
    import uuid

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
def sample_product(db, sample_supplier):
    """
    Creates a product + sku_master + inventory row in the test DB.
    Tests that need an existing product just add 'sample_product' as a parameter.
    Returns a dict with all three objects so tests can access any of them.
    """
    from app.models.product import Product
    from app.models.sku_master import SKUMaster
    from app.models.inventory import Inventory
    import uuid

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