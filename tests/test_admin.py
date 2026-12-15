
from datetime import datetime, timedelta, timezone

from app.models import User, URL
from app.core.token import create_access_token


def create_test_user(db_session, email, role="user"):
    user = User(
        email=email,
        hashed_password="test-hashed-password",
        role=role
    )

    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    return user


def get_auth_headers(user):
    token = create_access_token(
        data={"sub": str(user.id)}
    )

    return {
        "Authorization": f"Bearer {token}"
    }


def create_test_url(
    db_session,
    short_code,
    clicks=0,
    user_id=None,
    is_custom=False,
    expires_at=None
):
    url = URL(
        original_url="https://example.com",
        short_code=short_code,
        custom_alias_key=short_code if is_custom else None,
        clicks=clicks,
        is_custom=is_custom,
        user_id=user_id,
        expires_at=expires_at
    )

    db_session.add(url)
    db_session.commit()
    db_session.refresh(url)

    return url


# --------------------------------------------------
# AUTHENTICATION AND AUTHORIZATION TESTS
# --------------------------------------------------

def test_anonymous_user_cannot_access_admin_analytics(client):
    response = client.get("/api/admin/analytics")

    assert response.status_code == 401


def test_normal_user_cannot_access_admin_analytics(
    client,
    db_session
):
    user = create_test_user(
        db_session,
        "user@example.com",
        role="user"
    )

    headers = get_auth_headers(user)

    response = client.get(
        "/api/admin/analytics",
        headers=headers
    )

    assert response.status_code == 403


def test_admin_can_access_admin_analytics(
    client,
    db_session
):
    admin = create_test_user(
        db_session,
        "admin@example.com",
        role="admin"
    )

    headers = get_auth_headers(admin)

    response = client.get(
        "/api/admin/analytics",
        headers=headers
    )

    assert response.status_code == 200


# --------------------------------------------------
# GLOBAL ANALYTICS TEST
# --------------------------------------------------

def test_global_analytics_returns_correct_counts(
    client,
    db_session
):
    admin = create_test_user(
        db_session,
        "admin@example.com",
        role="admin"
    )

    normal_user = create_test_user(
        db_session,
        "user@example.com",
        role="user"
    )

    # User-owned active custom URL
    create_test_url(
        db_session,
        short_code="custom-one",
        clicks=5,
        user_id=normal_user.id,
        is_custom=True
    )

    # Anonymous active URL
    create_test_url(
        db_session,
        short_code="anonymous-one",
        clicks=3
    )

    # Anonymous expired URL
    create_test_url(
        db_session,
        short_code="anonymous-two",
        clicks=7,
        expires_at=datetime.now(timezone.utc) - timedelta(days=1)
    )

    headers = get_auth_headers(admin)

    response = client.get(
        "/api/admin/analytics",
        headers=headers
    )

    assert response.status_code == 200

    data = response.json()

    assert data["total_users"] == 2
    assert data["total_urls"] == 3
    assert data["total_clicks"] == 15
    assert data["active_urls"] == 2
    assert data["expired_urls"] == 1
    assert data["custom_urls"] == 1
    assert data["anonymous_urls"] == 2
