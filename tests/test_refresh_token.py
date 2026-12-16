
from datetime import datetime, timedelta, timezone
from app.database import Base, get_db
from app.main import app

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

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
    

def test_concurrent_refresh_requests_only_one_succeeds(tmp_path):
    # Use a file-based database so requests get independent connections.
    database_path = tmp_path / "concurrent_test.db"

    engine = create_engine(
        f"sqlite:///{database_path}",
        connect_args={
            "check_same_thread": False,
            "timeout": 30
        }
    )

    ConcurrentSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine
    )

    Base.metadata.create_all(bind=engine)

    # Create the user and refresh token in the dedicated test database.
    setup_db = ConcurrentSessionLocal()

    user = create_user(setup_db)
    old_token = "concurrent-refresh-token"
    create_refresh_record(setup_db, user, old_token)

    setup_db.close()

    # Give every API request its own SQLAlchemy session.
    def override_get_db():
        db = ConcurrentSessionLocal()
        try:
            yield db
        finally:
            db.close()

    previous_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    barrier = Barrier(2)

    def refresh_request():
        with TestClient(app) as thread_client:
            barrier.wait()
            return thread_client.post(
                "/api/auth/refresh",
                json={"refresh_token": old_token}
            )

    try:
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(refresh_request),
                executor.submit(refresh_request)
            ]

            responses = [future.result() for future in futures]

        statuses = sorted(response.status_code for response in responses)

        assert statuses == [200, 401]

    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override

        Base.metadata.drop_all(bind=engine)
        engine.dispose()
        

def test_refresh_token_with_outdated_version_is_rejected(client, db_session):
    from datetime import datetime, timedelta, timezone

    from app.models import User, RefreshToken
    from app.core.security import hash_password
    from app.core.token import hash_refresh_token

    user = User(
        email="old_version@example.com",
        hashed_password=hash_password("Password123!"),
        token_version=1
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    old_token = "old-version-refresh-token"

    record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(old_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        token_version=0
    )

    db_session.add(record)
    db_session.commit()

    response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": old_token}
    )

    assert response.status_code == 401
    assert response.json()["detail"] == (
        "Refresh token is no longer valid. Please log in again."
    )


def test_refresh_token_reuse_invalidates_access_token(client, db_session):
    from datetime import datetime, timedelta, timezone

    from app.models import User, RefreshToken
    from app.core.security import hash_password
    from app.core.token import (
        create_access_token,
        hash_refresh_token
    )

    user = User(
        email="reuse_access@example.com",
        hashed_password=hash_password("Password123!"),
        token_version=0
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    access_token = create_access_token({
        "sub": str(user.id),
        "ver": user.token_version
    })

    refresh_token = "reused-refresh-token"

    record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        token_version=user.token_version,
        revoked_at=datetime.now(timezone.utc)
    )

    db_session.add(record)
    db_session.commit()

    response = client.post(
        "/api/auth/refresh",
        json={"refresh_token": refresh_token}
    )

    assert response.status_code == 401

    db_session.refresh(user)
    assert user.token_version == 1

    protected_response = client.get(
        "/api/users/me",
        headers={"Authorization": f"Bearer {access_token}"}
    )

    assert protected_response.status_code == 401


