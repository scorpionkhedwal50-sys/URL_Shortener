
from datetime import datetime, timedelta, timezone

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from fastapi.testclient import TestClient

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

def test_reusing_revoked_refresh_token_revokes_all_sessions(
    client
):
    # Register and log in.
    client.post(
        "/api/auth/register",
        json={
            "email": "reuse@example.com",
            "password": "StrongPassword123"
        }
    )

    login_response = client.post(
        "/api/auth/login",
        json={
            "email": "reuse@example.com",
            "password": "StrongPassword123"
        }
    )
    
    print("LOGIN STATUS:", login_response.status_code)
    print("LOGIN RESPONSE:", login_response.json())

    assert login_response.status_code == 200

    first_refresh = login_response.json()["refresh_token"]

    # Rotate the first refresh token.
    refresh_response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": first_refresh}
    )

    assert refresh_response.status_code == 200

    second_refresh = refresh_response.json()["refresh_token"]

    # Reuse the old, revoked refresh token.
    reuse_response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": first_refresh}
    )

    assert reuse_response.status_code == 401

    # The newly issued refresh token should now also be revoked.
    second_response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": second_refresh}
    )

    assert second_response.status_code == 401
    

def test_concurrent_refresh_requests_only_one_succeeds(
    client,
    db_session
):
    user = create_user(db_session)
    old_token = "concurrent-refresh-token"
    create_refresh_record(db_session, user, old_token)

    barrier = Barrier(2)

    def refresh_request():
        # Each thread gets its own TestClient.
        with TestClient(client.app) as thread_client:
            barrier.wait()

            return thread_client.post(
                "/api/auth/refresh",
                json={"refresh_token": old_token}
            )

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(refresh_request)
            for _ in range(2)
        ]

        responses = [future.result() for future in futures]

    statuses = sorted(response.status_code for response in responses)

    assert statuses == [200, 401]
