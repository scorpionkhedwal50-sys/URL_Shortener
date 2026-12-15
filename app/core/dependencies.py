from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

import jwt

from app.database import get_db
from app.models import User
from app.core.token import verify_access_token

oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
)

optional_oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
    auto_error = False
)

def get_optional_current_user(token: str | None = Depends(optional_oauth2_scheme), db: Session = Depends(get_db)):
    if token is None:
        return None
    
    credentials_exception = HTTPException(
        status_code= 401,
        detail="Could not validate Credentials.",
        headers= {"WWW-Authenticate": "Bearer"}
    )
    
    try:
        payload = verify_access_token(token)
        user_id = payload.get("sub")
        
        if not isinstance(user_id, str) or not user_id.isdigit():
            raise credentials_exception
    except jwt.InvalidTokenError:
        raise credentials_exception
    
    user = db.query(user).filter(User.id==int(user_id)).first()
    if user is None:
        raise credentials_exception
    
    return user

def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials.",
        headers= {"WWWW-Authenticate": "Bearer"}
    )
    
    try:
        payload = verify_access_token(token)
        user_id = payload.get("sub")
        
        if not isinstance(user_id, str) or not user_id.isdigit():
            raise credentials_exception
    except (jwt.InvalidTokenError, ValueError):
        raise credentials_exception
    
    user = db.query(User).filter(User.id==int(user_id).first())
    if user is None:
        raise credentials_exception
    
    return user 