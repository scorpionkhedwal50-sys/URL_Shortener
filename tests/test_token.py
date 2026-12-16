import jwt
from datetime import datetime, timezone

from app.core.token import create_access_token
from app.core.config import SECRET_KEY, ALGORITHM, JWT_AUDIENCE, JWT_ISSUER


def test_create_access_token():
    token = create_access_token({
        "sub": "1",
        "ver": 0
    })

    payload = jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM],
        audience=JWT_AUDIENCE,
        issuer=JWT_ISSUER
    )

    assert payload["sub"] == "1"
    assert payload["iss"] == JWT_ISSUER
    assert payload["aud"] == JWT_AUDIENCE
    assert payload["type"] == "access"
    assert "exp" in payload
    assert "iat" in payload

    expiration = datetime.fromtimestamp(
        payload["exp"],
        tz=timezone.utc
    )

    assert expiration > datetime.now(timezone.utc)