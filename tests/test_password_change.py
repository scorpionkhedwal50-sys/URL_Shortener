
from datetime import datetime, timedelta, timezone

from app.models import User, RefreshToken
from app.core.security import hash_password, verify_password
from app.core.token import create_access_token, hash_refresh_token


def create_test_user(db_session):
    user = User(
        email="password@example.com",
        hashed_password=hash_password("OldPassword123!")
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def get_headers(user):
    token = create_access_token({"sub": str(user.id), "ver": user.token_version})
    return {"Authorization": f"Bearer {token}"}


def test_password_change_success(client, db_session):
    user = create_test_user(db_session)

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "OldPassword123!",
            "new_password": "NewPassword123!"
        },
        headers=get_headers(user)
    )

    assert response.status_code == 200

    db_session.refresh(user)
    assert verify_password(
        "NewPassword123!",
        user.hashed_password
    )


def test_password_change_wrong_current_password(client, db_session):
    user = create_test_user(db_session)

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "WrongPassword123!",
            "new_password": "NewPassword123!"
        },
        headers=get_headers(user)
    )

    assert response.status_code == 400


def test_password_change_same_password(client, db_session):
    user = create_test_user(db_session)

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "OldPassword123!",
            "new_password": "OldPassword123!"
        },
        headers=get_headers(user)
    )

    assert response.status_code == 400


def test_password_change_revokes_refresh_tokens(client, db_session):
    user = create_test_user(db_session)

    refresh_token = "active-refresh-token"

    record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_token),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7)
    )

    db_session.add(record)
    db_session.commit()

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "OldPassword123!",
            "new_password": "NewPassword123!"
        },
        headers=get_headers(user)
    )

    assert response.status_code == 200

    db_session.refresh(record)
    assert record.revoked_at is not None


def test_password_change_requires_authentication(client):
    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "OldPassword123!",
            "new_password": "NewPassword123!"
        }
    )

    assert response.status_code in (401, 403)
    

def test_password_change_invalidates_existing_access_token(client, db_session):
    user = create_test_user(db_session)

    # Generate an access token before changing the password.
    old_access_token = create_access_token({
        "sub": str(user.id),
        "ver": user.token_version
    })

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "OldPassword123!",
            "new_password": "NewPassword123!"
        },
        headers={
            "Authorization": f"Bearer {old_access_token}"
        }
    )

    assert response.status_code == 200

    # Verify token version was incremented.
    db_session.refresh(user)
    assert user.token_version == 1

    # Old access token must no longer work.
    protected_response = client.get(
        "/api/users/me",
        headers={
            "Authorization": f"Bearer {old_access_token}"
        }
    )

    assert protected_response.status_code == 401

def test_password_change_rejects_short_new_password(client, db_session):
    user = create_test_user(db_session)

    response = client.post(
        "/api/auth/change-password",
        json={
            "current_password": "OldPassword123!",
            "new_password": "short"
        },
        headers=get_headers(user)
    )

    assert response.status_code == 422

