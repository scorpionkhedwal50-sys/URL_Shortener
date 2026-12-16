from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func, update
from datetime import datetime, timezone

from fastapi import Request

from app.database import get_db
from app.models import User, RefreshToken
from app.schemas import UserCreate, UserResponse, UserLogin, RefreshTokenRequest, PasswordChangeRequest
from app.core.security import hash_password, verify_password
from app.core.token import create_access_token, hash_refresh_token, get_refresh_token_expiry, create_refresh_token
from app.core.limiter import limiter
from app.core.dependencies import get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(payload: UserCreate, db: Session = Depends(get_db)):
    email=str(payload.email).strip().lower()
    
    existing_user = db.query(User).filter(func.lower(User.email) == email).first()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail = "User already Exists."
        )
    
    new_user = User(
        email = email,
        hashed_password = hash_password(payload.password)
    )
    
    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
    except Exception:
        db.rollback()
        raise
    
    return new_user

@router.post("/login")
@limiter.limit("5/minute")
def login_user(
    request: Request,
    payload: UserLogin,
    db: Session = Depends(get_db)
):
    email = str(payload.email).strip().lower()

    user = db.query(User).filter(
        func.lower(User.email) == email
    ).first()

    if not user or not verify_password(
        payload.password,
        user.hashed_password
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    access_token = create_access_token(
        {"sub": str(user.id)}
    )
    
    refresh_token = create_refresh_token()
    
    refresh_token_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_token),
        expires_at=get_refresh_token_expiry()
    )

    db.add(refresh_token_record)
    db.commit()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }
    

@router.post("/refresh")
def refresh_access_token(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    token_hash = hash_refresh_token(payload.refresh_token)

    stored_token = db.query(RefreshToken).filter(
        RefreshToken.token_hash == token_hash
    ).first()

    if not stored_token:
        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token"
        )

    now = datetime.now(timezone.utc)

    # Detect reuse of an already revoked token.
    if stored_token.revoked_at is not None:
        db.query(RefreshToken).filter(
            RefreshToken.user_id == stored_token.user_id,
            RefreshToken.revoked_at.is_(None)
        ).update(
            {"revoked_at": now},
            synchronize_session=False
        )

        db.commit()

        raise HTTPException(
            status_code=401,
            detail="Refresh token reuse detected. Please log in again."
        )

    expires_at = stored_token.expires_at

    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        raise HTTPException(
            status_code=401,
            detail="Refresh token has expired"
        )

    user = db.query(User).filter(
        User.id == stored_token.user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    # Atomically claim the refresh token.
    result = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.id == stored_token.id,
            RefreshToken.revoked_at.is_(None)
        )
        .values(revoked_at=now)
    )

    # Another request already claimed this token.
    if result.rowcount == 0:
        db.query(RefreshToken).filter(
            RefreshToken.user_id == stored_token.user_id,
            RefreshToken.revoked_at.is_(None)
        ).update(
            {"revoked_at": now},
            synchronize_session=False
        )

        db.commit()

        raise HTTPException(
            status_code=401,
            detail="Refresh token reuse detected. Please log in again."
        )

    # Generate replacement tokens.
    new_refresh_token = create_refresh_token()

    new_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(new_refresh_token),
        expires_at=get_refresh_token_expiry()
    )

    db.add(new_record)

    access_token = create_access_token(
        {"sub": str(user.id)}
    )

    db.commit()

    return {
        "access_token": access_token,
        "refresh_token": new_refresh_token,
        "token_type": "bearer"
    }
    

@router.post("/logout")
def logout_user(
    payload: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    token_hash = hash_refresh_token(payload.refresh_token)

    stored_token = db.query(RefreshToken).filter(
        RefreshToken.token_hash == token_hash
    ).first()

    if not stored_token:
        raise HTTPException(
            status_code=401,
            detail="Invalid refresh token"
        )

    if stored_token.revoked_at is None:
        stored_token.revoked_at = datetime.now(timezone.utc)
        db.commit()

    return {"message": "Successfully logged out"}


@router.post("/change-password")
def change_password(
    payload: PasswordChangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    if not verify_password(
        payload.current_password,
        current_user.hashed_password
    ):
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect"
        )

    if verify_password(
        payload.new_password,
        current_user.hashed_password
    ):
        raise HTTPException(
            status_code=400,
            detail="New password must be different"
        )

    current_user.hashed_password = hash_password(
        payload.new_password
    )

    now = datetime.now(timezone.utc)

    db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id,
        RefreshToken.revoked_at.is_(None)
    ).update(
        {RefreshToken.revoked_at: now},
        synchronize_session=False
    )

    db.commit()

    return {"message": "Password changed successfully"}
