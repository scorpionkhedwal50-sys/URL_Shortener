
import jwt
import pytest

from datetime import datetime, timedelta, timezone

from app.core.config import SECRET_KEY, ALGORITHM
from app.core.token import (
    create_access_token,
    verify_access_token,
    JWT_ISSUER,
    JWT_AUDIENCE
)


def test_access_token_contains_required_claims():
    token = create_access_token({"sub": "1"})

    payload = verify_access_token(token)

    assert payload["sub"] == "1"
    assert payload["type"] == "access"
    assert payload["iss"] == JWT_ISSUER
    assert payload["aud"] == JWT_AUDIENCE
    assert "iat" in payload
    assert "exp" in payload


def test_expired_token_is_rejected():
    payload = {
        "sub": "1",
        "type": "access",
        "iss": JWT_ISSUER,
        "aud": JWT_AUDIENCE,
        "exp": datetime.now(timezone.utc) - timedelta(minutes=1)
    }

    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    with pytest.raises(jwt.InvalidTokenError):
        verify_access_token(token)


def test_wrong_issuer_is_rejected():
    payload = {
        "sub": "1",
        "type": "access",
        "iss": "wrong-issuer",
        "aud": JWT_AUDIENCE,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5)
    }

    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    with pytest.raises(jwt.InvalidTokenError):
        verify_access_token(token)


def test_wrong_audience_is_rejected():
    payload = {
        "sub": "1",
        "type": "access",
        "iss": JWT_ISSUER,
        "aud": "wrong-audience",
        "exp": datetime.now(timezone.utc) + timedelta(minutes=5)
    }

    token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

    with pytest.raises(jwt.InvalidTokenError):
        verify_access_token(token)


def test_wrong_token_type_is_rejected():
    with pytest.raises(ValueError):
        create_access_token({
            "sub": "1",
            "type": "refresh"
        })