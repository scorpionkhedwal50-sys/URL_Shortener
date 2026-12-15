
from datetime import datetime, timedelta, timezone


def test_create_url_with_future_expiration(client):
    future_date = (
        datetime.now(timezone.utc) + timedelta(days=7)
    ).isoformat()

    response = client.post(
        "/api/shorten",
        json={
            "original_url": "https://example.com",
            "expires_at": future_date
        }
    )

    assert response.status_code == 200


def test_reject_past_expiration(client):
    past_date = (
        datetime.now(timezone.utc) - timedelta(days=1)
    ).isoformat()

    response = client.post(
        "/api/shorten",
        json={
            "original_url": "https://example.com",
            "expires_at": past_date
        }
    )

    assert response.status_code == 422


def test_reject_expiration_without_timezone(client):
    future_date = (
        datetime.now(timezone.utc) + timedelta(days=7)
    ).strftime("%Y-%m-%dT%H:%M:%S")

    response = client.post(
        "/api/shorten",
        json={
            "original_url": "https://example.com",
            "expires_at": future_date
        }
    )

    assert response.status_code == 422



def test_expired_url_returns_410(client, db_session):
    from app.models import URL

    expired_url = URL(
        original_url="https://example.com",
        short_code="expired-test",
        custom_alias_key="expired-test",
        is_custom=True,
        expires_at=datetime.now(timezone.utc) - timedelta(days=1),
        clicks=0
    )

    db_session.add(expired_url)
    db_session.commit()

    response = client.get(
        "/expired-test",
        follow_redirects=False
    )

    assert response.status_code == 410
    assert response.json()["detail"] == "This short URL has expired."


def test_expired_url_does_not_increment_clicks(client, db_session):
    from app.models import URL

    expired_url = URL(
        original_url="https://example.com",
        short_code="expired-click-test",
        custom_alias_key="expired-click-test",
        is_custom=True,
        expires_at=datetime.now(timezone.utc) - timedelta(days=1),
        clicks=0
    )

    db_session.add(expired_url)
    db_session.commit()

    response = client.get(
        "/expired-click-test",
        follow_redirects=False
    )

    db_session.refresh(expired_url)

    assert response.status_code == 410
    assert expired_url.clicks == 0
