
import pytest
import jwt

from app.core.token import create_access_token, verify_access_token
from app.core.config import SECRET_KEY, ALGORITHM


def test_access_token_contains_required_claims():
    token = create_access_token({
        "sub": "1",
        "ver": 0
    })

    payload = verify_access_token(token)

    assert payload["sub"] == "1"
    assert payload["ver"] == 0
    assert payload["type"] == "access"
    assert "iat" in payload
    assert "exp" in payload
    assert payload["iss"] == "url-shortener"
    assert payload["aud"] == "url-shortener-api"


def test_tampered_token_is_rejected():
    token = create_access_token({
        "sub": "1",
        "ver": 0
    })

    tampered_token = token[:-5] + "abcde"

    with pytest.raises(jwt.InvalidTokenError):
        verify_access_token(tampered_token)


def test_wrong_token_type_is_rejected():
    with pytest.raises(ValueError):
        create_access_token({
            "sub": "1",
            "ver": 0,
            "type": "refresh"
        })


def test_token_without_version_is_rejected():
    with pytest.raises(ValueError):
        create_access_token({
            "sub": "1"
        })


def test_token_with_wrong_audience_is_rejected():
    token = jwt.encode(
        {
            "sub": "1",
            "ver": 0,
            "iat": 1800000000,
            "exp": 1900000000,
            "iss": "url-shortener",
            "aud": "wrong-audience",
            "type": "access"
        },
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    with pytest.raises(jwt.InvalidTokenError):
        verify_access_token(token)
