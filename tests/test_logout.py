
from datetime import datetime, timedelta, timezone

from app.models import User, RefreshToken
from app.core.security import hash_password
from app.core.token import hash_refresh_token


def test_logout_revokes_refresh_token(client, db_session):
    user = User(
        email="logout@example.com",
        hashed_password=hash_password("Password123!")
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    token = "logout-test-token"

    record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7)
    )
    db_session.add(record)
    db_session.commit()

    response = client.post(
        "/api/auth/logout",
        json={"refresh_token": token}
    )

    assert response.status_code == 200

    db_session.refresh(record)
    assert record.revoked_at is not None


def test_logout_rejects_invalid_token(client):
    response = client.post(
        "/api/auth/logout",
        json={"refresh_token": "invalid-token"}
    )

    assert response.status_code == 401


def test_logout_is_idempotent(client, db_session):
    user = User(
        email="logout2@example.com",
        hashed_password=hash_password("Password123!")
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    token = "already-revoked-token"

    record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        revoked_at=datetime.now(timezone.utc)
    )
    db_session.add(record)
    db_session.commit()

    response = client.post(
        "/api/auth/logout",
        json={"refresh_token": token}
    )

    assert response.status_code == 200
