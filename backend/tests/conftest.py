"""Tests run against a separate MySQL database whose table is rebuilt for each test."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import build_database_url, get_db
from app.main import app

SCHEMA_FILE = Path(__file__).resolve().parents[2] / "database" / "schema.sql"


def create_table_statement() -> str:
    # Build the test table from the real schema so the two cannot drift apart.
    schema = SCHEMA_FILE.read_text(encoding="utf-8")
    return schema[schema.index("CREATE TABLE") :].rstrip().rstrip(";")


@pytest.fixture(scope="session")
def test_engine():
    name = settings.test_db_name
    if name == settings.db_name or not name.endswith("_test"):
        pytest.exit("TEST_DB_NAME must end in '_test' and differ from DB_NAME", returncode=1)
    engine = create_engine(build_database_url(name))
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(test_engine):
    with test_engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS listing_master"))
        connection.execute(text(create_table_statement()))
    return sessionmaker(bind=test_engine)


@pytest.fixture
def client(session_factory):
    def override_get_db():
        with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


def make_listing(**changes) -> dict:
    listing = {
        "business_name": "Amber Bakery",
        "category": "Bakery",
        "city": "Pune",
        "address": "1 Station Road",
        "phone": "+91 00000 11111",
        "source": "Synthetic Sample",
    }
    return {**listing, **changes}


SEED_LISTINGS = [
    make_listing(),
    make_listing(business_name="Blue Pharmacy", category="Pharmacy", phone=None),
    make_listing(business_name="Cedar Bakery", city="Delhi"),
    make_listing(business_name="Coral Salon", category="Salon", city="Delhi", source="Other"),
    make_listing(business_name="100% Fresh_Mart", category="Grocery Store", city="Delhi"),
]


@pytest.fixture
def seeded_client(client):
    response = client.post("/api/listings/bulk", json={"listings": SEED_LISTINGS})
    assert response.status_code == 200
    return client
