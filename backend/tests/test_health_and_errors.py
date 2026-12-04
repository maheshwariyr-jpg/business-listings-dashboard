import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app


@pytest.fixture
def offline_client():
    # Nothing listens on port 1, so every query fails like a stopped MySQL server.
    engine = create_engine("mysql+pymysql://nobody:secret@127.0.0.1:1/none")
    factory = sessionmaker(bind=engine)

    def override_get_db():
        with factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def test_health_ok(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "connected"}


def test_health_reports_unavailable_database(offline_client):
    response = offline_client.get("/api/health")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "disconnected"}


@pytest.mark.parametrize(
    "path", ["/api/listings", "/api/dashboard/summary", "/api/dashboard/filters"]
)
def test_database_failure_hides_internal_details(offline_client, path):
    response = offline_client.get(path)

    assert response.status_code == 503
    assert response.json() == {"detail": "The database is unavailable"}


def test_cors_allows_only_configured_origins(client):
    allowed = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    blocked = client.get("/api/health", headers={"Origin": "http://evil.example"})

    assert allowed.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "access-control-allow-origin" not in blocked.headers
