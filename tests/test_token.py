import jwt
from datetime import datetime, timezone

from app.core.token import create_access_token
from app.core.config import SECRET_KEY, ALGORITHM


def test_create_access_token():
    token = create_access_token({"sub": "1"})

    payload = jwt.decode(
        token,
        SECRET_KEY,
        algorithms=[ALGORITHM]
    )

    assert payload["sub"] == "1"
    assert "exp" in payload

    expiration = datetime.fromtimestamp(
        payload["exp"],
        tz=timezone.utc
    )

    assert expiration > datetime.now(timezone.utc)