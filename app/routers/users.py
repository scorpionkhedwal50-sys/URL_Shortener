from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, or_

from app.models import User, URL, RefreshToken
from app.schemas import UserResponse, AliasUpdate
from app.core.dependencies import get_current_user
from app.database import get_db
from app.utils import normalize_alias
from app.core.security import verify_password


router = APIRouter(
    prefix="/api/users",
    tags=["Users"]
)


@router.get("/me", response_model=UserResponse)
def get_my_profile(
    current_user: User = Depends(get_current_user)
):
    return current_user


@router.get("/my-urls")
def get_my_urls(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    urls = (
        db.query(URL)
        .filter(URL.user_id == current_user.id)
        .order_by(URL.created_at.desc())
        .all()
    )

    return urls



@router.delete(
    "/my-urls/{url_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def delete_my_url(
    url_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    url = db.query(URL).filter(
        URL.id == url_id,
        URL.user_id == current_user.id
    ).first()

    if url is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="URL not found."
        )

    db.delete(url)
    db.commit()

    return None



@router.patch("/my-urls/{url_id}/alias")
def update_my_url_alias(
    url_id: int,
    payload: AliasUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    url = db.query(URL).filter(
        URL.id == url_id,
        URL.user_id == current_user.id
    ).first()

    if url is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="URL not found."
        )

    try:
        alias = normalize_alias(payload.custom_alias)

        existing = db.query(URL).filter(
            URL.id != url.id,
            or_(
                func.lower(URL.short_code) == alias,
                func.lower(URL.custom_alias_key) == alias
            )
        ).first()

        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This alias is already in use."
            )

        url.short_code = alias
        url.custom_alias_key = alias
        url.is_custom = True

        db.commit()
        db.refresh(url)

        return {
            "message": "Alias updated successfully.",
            "short_code": url.short_code,
            "is_custom": url.is_custom
        }

    except ValueError as error:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This alias is already in use."
        )



@router.get("/analytics")
def get_my_analytics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user_urls = db.query(URL).filter(
        URL.user_id == current_user.id
    )

    total_urls = user_urls.count()

    total_clicks = (
        db.query(func.coalesce(func.sum(URL.clicks), 0))
        .filter(URL.user_id == current_user.id)
        .scalar()
    )

    now = datetime.now(timezone.utc).replace(tzinfo=None)

    expired_urls = user_urls.filter(
        URL.expires_at.isnot(None),
        URL.expires_at <= now
    ).count()

    custom_urls = user_urls.filter(
        URL.is_custom.is_(True)
    ).count()

    return {
        "total_urls": total_urls,
        "total_clicks": total_clicks,
        "active_urls": total_urls - expired_urls,
        "expired_urls": expired_urls,
        "custom_urls": custom_urls
    }


@router.get("/my-urls/{url_id}/analytics")
def get_url_analytics(
    url_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    url = db.query(URL).filter(
        URL.id == url_id,
        URL.user_id == current_user.id
    ).first()

    if url is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="URL not found."
        )

    is_expired = False

    if url.expires_at is not None:
        expiration = url.expires_at

        if expiration.tzinfo is None:
            expiration = expiration.replace(tzinfo=timezone.utc)

        is_expired = datetime.now(timezone.utc) >= expiration

    return {
        "url_id": url.id,
        "original_url": url.original_url,
        "short_code": url.short_code,
        "clicks": url.clicks,
        "is_custom": url.is_custom,
        "created_at": url.created_at,
        "expires_at": url.expires_at,
        "is_expired": is_expired
    }



@router.delete("/me")
def delete_my_account(
    current_password: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if not verify_password(
        current_password,
        current_user.hashed_password
    ):
        raise HTTPException(
            status_code=400,
            detail="Incorrect password"
        )

    # Preserve URLs but remove their ownership
    db.query(URL).filter(
        URL.user_id == current_user.id
    ).update(
        {URL.user_id: None},
        synchronize_session=False
    )

    # Explicitly delete refresh tokens
    db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id
    ).delete(synchronize_session=False)

    # Delete the user
    db.delete(current_user)

    db.commit()

    return {"message": "Account deleted successfully"}
