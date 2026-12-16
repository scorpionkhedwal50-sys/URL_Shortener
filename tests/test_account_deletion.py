
from datetime import datetime, timedelta, timezone

from app.models import User, URL, RefreshToken
from app.core.security import hash_password
from app.core.token import create_access_token, hash_refresh_token


def create_test_user(db_session):
    user = User(
        email="delete@example.com",
        hashed_password=hash_password("Password123!")
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def get_headers(user):
    token = create_access_token({
    "sub": str(user.id),
    "ver": user.token_version
})
    return {"Authorization": f"Bearer {token}"}


def test_account_deletion_success(client, db_session):
    user = create_test_user(db_session)

    response = client.delete(
        "/api/users/me",
        params={"current_password": "Password123!"},
        headers=get_headers(user)
    )

    assert response.status_code == 200

    deleted_user = db_session.query(User).filter(
        User.id == user.id
    ).first()

    assert deleted_user is None


def test_account_deletion_wrong_password(client, db_session):
    user = create_test_user(db_session)

    response = client.delete(
        "/api/users/me",
        params={"current_password": "WrongPassword123!"},
        headers=get_headers(user)
    )

    assert response.status_code == 400

    existing_user = db_session.query(User).filter(
        User.id == user.id
    ).first()

    assert existing_user is not None


def test_account_deletion_requires_authentication(client):
    response = client.delete(
        "/api/users/me",
        params={"current_password": "Password123!"}
    )

    assert response.status_code in (401, 403)


def test_account_deletion_preserves_urls(client, db_session):
    user = create_test_user(db_session)

    url = URL(
        original_url="https://example.com",
        short_code="delete-test",
        user_id=user.id
    )
    db_session.add(url)
    db_session.commit()
    db_session.refresh(url)

    url_id = url.id

    response = client.delete(
        "/api/users/me",
        params={"current_password": "Password123!"},
        headers=get_headers(user)
    )

    assert response.status_code == 200

    preserved_url = db_session.query(URL).filter(
        URL.id == url_id
    ).first()

    assert preserved_url is not None
    assert preserved_url.user_id is None


def test_account_deletion_removes_refresh_tokens(client, db_session):
    user = create_test_user(db_session)

    refresh_token = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token("delete-refresh-token"),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7)
    )
    db_session.add(refresh_token)
    db_session.commit()

    response = client.delete(
        "/api/users/me",
        params={"current_password": "Password123!"},
        headers=get_headers(user)
    )

    assert response.status_code == 200

    remaining_tokens = db_session.query(RefreshToken).filter(
        RefreshToken.user_id == user.id
    ).count()

    assert remaining_tokens == 0


def test_account_deletion_does_not_affect_other_users(client, db_session):
    user1 = create_test_user(db_session)

    user2 = User(
        email="another-user@example.com",
        hashed_password=hash_password("Password123!")
    )
    db_session.add(user2)
    db_session.commit()
    db_session.refresh(user2)

    response = client.delete(
        "/api/users/me",
        params={"current_password": "Password123!"},
        headers=get_headers(user1)
    )

    assert response.status_code == 200

    remaining_user = db_session.query(User).filter(
        User.id == user2.id
    ).first()

    assert remaining_user is not None
