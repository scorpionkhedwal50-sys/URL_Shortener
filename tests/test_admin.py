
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
        data={
            "sub": str(user.id),
            "ver": user.token_version
        }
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


def test_admin_can_get_top_urls(client, db_session):
    admin = create_test_user(
        db_session,
        "admin@example.com",
        role="admin"
    )

    create_test_url(db_session, "low-clicks", clicks=5)
    create_test_url(db_session, "high-clicks", clicks=100)
    create_test_url(db_session, "medium-clicks", clicks=25)

    response = client.get(
        "/api/admin/top-urls",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 3
    assert data[0]["short_code"] == "high-clicks"
    assert data[1]["short_code"] == "medium-clicks"
    assert data[2]["short_code"] == "low-clicks"


def test_top_urls_respects_limit(client, db_session):
    admin = create_test_user(
        db_session,
        "admin@example.com",
        role="admin"
    )

    create_test_url(db_session, "url-one", clicks=50)
    create_test_url(db_session, "url-two", clicks=30)
    create_test_url(db_session, "url-three", clicks=10)

    response = client.get(
        "/api/admin/top-urls?limit=2",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200
    assert len(response.json()) == 2



def test_admin_can_view_user_activity(client, db_session):
    admin = create_test_user(
        db_session, "admin@example.com", role="admin"
    )

    user = create_test_user(
        db_session, "activity@example.com"
    )

    create_test_url(
        db_session, "activity-one", clicks=20,
        user_id=user.id
    )

    create_test_url(
        db_session, "activity-two", clicks=30,
        user_id=user.id
    )

    response = client.get(
        "/api/admin/user-activity",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200

    data = response.json()

    activity = next(
        item for item in data
        if item["email"] == "activity@example.com"
    )

    assert activity["total_urls"] == 2
    assert activity["total_clicks"] == 50
    assert activity["last_url_created_at"] is not None


def test_user_without_urls_has_zero_activity(client, db_session):
    admin = create_test_user(
        db_session, "admin@example.com", role="admin"
    )

    user = create_test_user(
        db_session, "inactive@example.com"
    )

    response = client.get(
        "/api/admin/user-activity",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200

    data = response.json()

    activity = next(
        item for item in data
        if item["email"] == "inactive@example.com"
    )

    assert activity["total_urls"] == 0
    assert activity["total_clicks"] == 0
    assert activity["last_url_created_at"] is None
    
def test_admin_can_view_url_trends(client, db_session):
    admin = create_test_user(
        db_session,
        "admin_trends@example.com",
        role="admin"
    )

    response = client.get(
        "/api/admin/url-trends",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-07"
        },
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200

    data = response.json()

    assert data["start_date"] == "2026-12-01"
    assert data["end_date"] == "2026-12-07"
    assert "total_urls_created" in data
    assert len(data["daily_trends"]) == 7
    
def test_url_trends_daily_counts(client, db_session):
    admin = create_test_user(
        db_session,
        "admin_counts@example.com",
        role="admin"
    )

    url1 = create_test_url(db_session, short_code="trend1")
    url2 = create_test_url(db_session, short_code="trend2")
    url3 = create_test_url(db_session, short_code="trend3")

    url1.created_at = datetime(
        2026, 12, 1, 10, 0, tzinfo=timezone.utc
    )
    url2.created_at = datetime(
        2026, 12, 1, 15, 0, tzinfo=timezone.utc
    )
    url3.created_at = datetime(
        2026, 12, 3, 12, 0, tzinfo=timezone.utc
    )

    db_session.commit()

    response = client.get(
        "/api/admin/url-trends",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-03"
        },
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200

    trends = response.json()["daily_trends"]

    assert trends == [
        {"date": "2026-12-01", "count": 2},
        {"date": "2026-12-02", "count": 0},
        {"date": "2026-12-03", "count": 1}
    ]

    assert response.json()["total_urls_created"] == 3
    
def test_url_trends_invalid_date_range(client, db_session):
    admin = create_test_user(
        db_session,
        "admin_invalid_date@example.com",
        role="admin"
    )

    response = client.get(
        "/api/admin/url-trends",
        params={
            "start_date": "2026-12-10",
            "end_date": "2026-12-01"
        },
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 400
    
def test_normal_user_cannot_view_url_trends(client, db_session):
    user = create_test_user(
        db_session,
        "user_trends@example.com"
    )

    response = client.get(
        "/api/admin/url-trends",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-07"
        },
        headers=get_auth_headers(user)
    )

    assert response.status_code == 403
    
def test_unauthenticated_user_cannot_view_url_trends(client):
    response = client.get(
        "/api/admin/url-trends",
        params={
            "start_date": "2026-12-01",
            "end_date": "2026-12-07"
        }
    )

    assert response.status_code == 401
    
def test_admin_can_view_inactive_users(client, db_session):
    admin = create_test_user(
        db_session,
        "admin_inactive@example.com",
        role="admin"
    )

    response = client.get(
        "/api/admin/inactive-users",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200

    data = response.json()

    assert data["inactive_period_days"] == 30
    assert "inactive_users" in data
    assert "total_inactive_users" in data
    
def test_user_without_urls_is_inactive(client, db_session):
    admin = create_test_user(
        db_session,
        "admin_no_urls@example.com",
        role="admin"
    )

    user = create_test_user(
        db_session,
        "no_urls@example.com"
    )

    response = client.get(
        "/api/admin/inactive-users",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200

    inactive_users = response.json()["inactive_users"]

    user_data = next(
        item for item in inactive_users
        if item["user_id"] == user.id
    )

    assert user_data["last_url_created_at"] is None
    assert user_data["total_urls"] == 0
    
def test_recently_active_user_is_not_inactive(client, db_session):
    admin = create_test_user(
        db_session,
        "admin_active@example.com",
        role="admin"
    )

    user = create_test_user(
        db_session,
        "active_user@example.com"
    )

    url = create_test_url(
        db_session,
        short_code="recent-active"
    )

    url.user_id = user.id
    url.created_at = datetime.now(timezone.utc) - timedelta(days=5)

    db_session.commit()

    response = client.get(
        "/api/admin/inactive-users?days=30",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200

    inactive_ids = [
        item["user_id"]
        for item in response.json()["inactive_users"]
    ]

    assert user.id not in inactive_ids
    
def test_old_activity_user_is_inactive(client, db_session):
    admin = create_test_user(
        db_session,
        "admin_old_activity@example.com",
        role="admin"
    )

    user = create_test_user(
        db_session,
        "old_activity@example.com"
    )

    url = create_test_url(
        db_session,
        short_code="old-activity"
    )

    url.user_id = user.id
    url.created_at = datetime.now(timezone.utc) - timedelta(days=60)

    db_session.commit()

    response = client.get(
        "/api/admin/inactive-users?days=30",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 200

    inactive_users = response.json()["inactive_users"]

    user_data = next(
        item for item in inactive_users
        if item["user_id"] == user.id
    )

    assert user_data["total_urls"] == 1

def test_inactive_users_invalid_days(client, db_session):
    admin = create_test_user(
        db_session,
        "admin_invalid_days@example.com",
        role="admin"
    )

    response = client.get(
        "/api/admin/inactive-users?days=0",
        headers=get_auth_headers(admin)
    )

    assert response.status_code == 422
    
def test_normal_user_cannot_view_inactive_users(client, db_session):
    user = create_test_user(
        db_session,
        "regular_inactive@example.com"
    )

    response = client.get(
        "/api/admin/inactive-users",
        headers=get_auth_headers(user)
    )

    assert response.status_code == 403