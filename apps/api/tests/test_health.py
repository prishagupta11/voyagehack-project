from fastapi.testclient import TestClient

from app.config import settings
from app.main import app

client = TestClient(app)


def test_health_returns_ok_and_version() -> None:
    response = client.get("/health", headers={"Origin": settings.web_origin})
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": settings.app_version}
    assert response.headers.get("access-control-allow-origin") == settings.web_origin
