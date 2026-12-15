
from datetime import datetime, timedelta, timezone

from app.models import User, RefreshToken
from app.core.security import hash_password
from app.core.token import hash_refresh_token


def create_user(db_session):
    user = User(
        email="refresh@example.com",
        hashed_password=hash_password("Password123!")
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def create_refresh_record(db_session, user, token, expires_at=None):
    record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(token),
        expires_at=expires_at or (
            datetime.now(timezone.utc) + timedelta(days=7)
        )
    )
    db_session.add(record)
    db_session.commit()
    return record


def test_valid_refresh_token(client, db_session):
    user = create_user(db_session)
    old_token = "valid-refresh-token"
    create_refresh_record(db_session, user, old_token)

    response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": old_token}
    )

    assert response.status_code == 200

    data = response.json()
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["refresh_token"] != old_token
    assert data["token_type"] == "bearer"

    old_record = db_session.query(RefreshToken).filter_by(
        token_hash=hash_refresh_token(old_token)
    ).first()

    assert old_record.revoked_at is not None


def test_refresh_token_cannot_be_reused(client, db_session):
    user = create_user(db_session)
    old_token = "reusable-refresh-token"
    create_refresh_record(db_session, user, old_token)

    first_response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": old_token}
    )
    assert first_response.status_code == 200

    second_response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": old_token}
    )
    assert second_response.status_code == 401


def test_invalid_refresh_token(client):
    response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": "invalid-token"}
    )

    assert response.status_code == 401


def test_expired_refresh_token(client, db_session):
    user = create_user(db_session)
    expired_token = "expired-refresh-token"

    create_refresh_record(
        db_session,
        user,
        expired_token,
        expires_at=datetime.now(timezone.utc) - timedelta(days=1)
    )

    response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": expired_token}
    )

    assert response.status_code == 401

