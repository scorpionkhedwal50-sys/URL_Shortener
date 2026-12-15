from fastapi.testclient import TestClient

from app.main import app
from app.core.limiter import limiter


def test_login_rate_limit():
    limiter.reset()

    with TestClient(app) as client:
        for _ in range(5):
            response = client.post(
                "/api/auth/login",
                json={
                    "email": "unknown@example.com",
                    "password": "WrongPassword123"
                }
            )

            assert response.status_code == 401

        response = client.post(
            "/api/auth/login",
            json={
                "email": "unknown@example.com",
                "password": "WrongPassword123"
            }
        )

        assert response.status_code == 429

    limiter.reset()
    
def test_url_creation_rate_limit():
    limiter.reset()

    with TestClient(app) as client:
        for i in range(10):
            response = client.post(
                "/api/shorten",
                json={
                    "original_url": f"https://example.com/page{i}"
                }
            )

            assert response.status_code == 200

        response = client.post(
            "/api/shorten",
            json={
                "original_url": "https://example.com/extra"
            }
        )

        assert response.status_code == 429

    limiter.reset()