from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from fastapi import Request

from app.database import get_db
from app.models import User
from app.schemas import UserCreate, UserResponse,UserLogin
from app.core.security import hash_password, verify_password
from app.core.token import create_access_token
from app.core.limiter import limiter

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
        hased_password = hash_password(payload.password)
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

    return {
        "access_token": access_token,
        "token_type": "bearer"
    }