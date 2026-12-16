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
@limiter.limit("5/minute")
def register_user(
    request: Request,
    payload: UserCreate,
    db: Session = Depends(get_db)
):
    email = str(payload.email).strip().lower()

    existing_user = db.query(User).filter(
        func.lower(User.email) == email
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="User already exists."
        )

    new_user = User(
        email=email,
        hashed_password=hash_password(payload.password),
        role="user"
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
        {
            "sub": str(user.id),
            "ver": user.token_version
        },
    )
    
    refresh_token = create_refresh_token()
    
    refresh_token_record = RefreshToken(
        user_id=user.id,
        token_hash=hash_refresh_token(refresh_token),
        expires_at=get_refresh_token_expiry(),
        token_version=user.token_version
    )

    db.add(refresh_token_record)
    db.commit()

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }
    


@router.post("/refresh")
@limiter.limit("10/minute")
def refresh_access_token(
    request: Request,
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
        user = db.query(User).filter(
            User.id == stored_token.user_id
        ).first()

        if user:
            user.token_version += 1

            db.query(RefreshToken).filter(
                RefreshToken.user_id == user.id,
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

    # Validate the token version.
    if stored_token.token_version != user.token_version:
        raise HTTPException(
            status_code=401,
            detail="Refresh token is no longer valid. Please log in again."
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
        user.token_version += 1

        db.query(RefreshToken).filter(
            RefreshToken.user_id == user.id,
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
        expires_at=get_refresh_token_expiry(),
        token_version=user.token_version
    )

    db.add(new_record)

    access_token = create_access_token({
        "sub": str(user.id),
        "ver": user.token_version
    })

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

    # Repeated logout requests should not change anything.
    if stored_token.revoked_at is not None:
        return {
            "message": "Successfully logged out"
        }

    user = db.query(User).filter(
        User.id == stored_token.user_id
    ).first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User not found"
        )

    # Invalidate all existing access tokens.
    user.token_version += 1

    # Revoke all active refresh tokens.
    now = datetime.now(timezone.utc)

    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked_at.is_(None)
    ).update(
        {"revoked_at": now},
        synchronize_session=False
    )

    db.commit()

    return {
        "message": "Successfully logged out from all devices"
    }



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

    # Update password
    current_user.hashed_password = hash_password(
        payload.new_password
    )

    # Invalidate all previously issued access tokens
    current_user.token_version += 1

    # Revoke all active refresh tokens
    now = datetime.now(timezone.utc)

    db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id,
        RefreshToken.revoked_at.is_(None)
    ).update(
        {RefreshToken.revoked_at: now},
        synchronize_session=False
    )

    db.commit()

    return {
        "message": "Password changed successfully"
    }

