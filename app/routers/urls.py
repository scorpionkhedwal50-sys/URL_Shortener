from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session
from fastapi import HTTPException
from fastapi.responses import RedirectResponse
from datetime import datetime, timezone

from app.models import URL, User
from app.database import get_db
from app.schemas import URLCreate
from app.services.url_service import create_short_url
from app.core.dependencies import get_optional_current_user
from app.core.limiter import limiter

router = APIRouter()


@router.post("/api/shorten")
@limiter.limit("10/minute")
def shorten_url(
    payload: URLCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_current_user)
):
    new_url = create_short_url(
        original_url=str(payload.original_url),
        custom_alias=payload.custom_alias,
        db=db,
        user=current_user,
        expires_at=payload.expires_at
    )

    base_url = str(request.base_url).rstrip("/")

    return {
        "original_url": new_url.original_url,
        "short_code": new_url.short_code,
        "short_url": f"{base_url}/{new_url.short_code}",
        "is_custom": new_url.is_custom
    }



@router.get("/{short_code}")
def redirect_url(
    short_code: str,
    db: Session = Depends(get_db)
):
    # Exact match first (Base62 is case-sensitive)
    url = db.query(URL).filter(
        URL.short_code == short_code
    ).first()

    # Case-insensitive custom alias lookup
    if not url:
        url = db.query(URL).filter(
            URL.custom_alias_key == short_code.lower()
        ).first()

    if not url:
        raise HTTPException(
            status_code=404,
            detail="Short URL not found."
        )

    # Check expiration
    if url.expires_at is not None:
        expiration = url.expires_at

        # SQLite may return a naive datetime
        if expiration.tzinfo is None:
            expiration = expiration.replace(tzinfo=timezone.utc)

        if datetime.now(timezone.utc) >= expiration:
            raise HTTPException(
                status_code=410,
                detail="This short URL has expired."
            )

    # Increment clicks only for active URLs
    url.clicks += 1
    db.commit()

    return RedirectResponse(
        url=url.original_url,
        status_code=302
    )
