
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
import jwt

from app.database import get_db
from app.models import User
from app.core.token import verify_access_token


bearer_scheme = HTTPBearer(auto_error=False)


def _get_user_from_token(token: str, db: Session):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers={"WWW-Authenticate": "Bearer"}
    )

    try:
        payload = verify_access_token(token)

        user_id = payload.get("sub")
        token_version = payload.get("ver")

        # Validate user ID
        if not isinstance(user_id, str) or not user_id.isdigit():
            raise credentials_exception

        # Validate token version
        if (
            not isinstance(token_version, int)
            or isinstance(token_version, bool)
        ):
            raise credentials_exception

    except jwt.InvalidTokenError:
        raise credentials_exception

    # Fetch user from database
    user = db.query(User).filter(
        User.id == int(user_id)
    ).first()

    if user is None:
        raise credentials_exception

    # Check whether token has been invalidated
    if token_version != user.token_version:
        raise credentials_exception

    return user


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    return _get_user_from_token(credentials.credentials, db)


def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    if credentials is None:
        return None

    return _get_user_from_token(credentials.credentials, db)


def get_current_admin(
    current_user: User = Depends(get_current_user)
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required."
        )

    return current_user
