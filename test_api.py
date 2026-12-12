
from fastapi.testclient import TestClient

from backend.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}


def test_home():
    response = client.get("/")

    assert response.status_code == 200


def test_create_issue():
    response = client.post(
        "/issues",
        json={
            "title": "Dashboard showing incorrect numbers",
            "description": "The collection dashboard shows incorrect totals."
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["title"] == "Dashboard showing incorrect numbers"
    assert data["category"] == "unclassified"
    assert data["status"] == "new"


def test_invalid_issue():
    response = client.post(
        "/issues",
        json={
            "title": "A",
            "description": "Wrong"
        }
    )

    assert response.status_code == 422


def test_get_issues():
    response = client.get("/issues")

    assert response.status_code == 200
    assert isinstance(response.json(), list)
