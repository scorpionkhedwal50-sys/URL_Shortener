
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import URL

router = APIRouter()


@router.get("/api/stats/{short_code}")
def get_url_stats(
    short_code: str,
    db: Session = Depends(get_db)
):
    url = db.query(URL).filter(
        URL.short_code == short_code
    ).first()

    if not url:
        url = db.query(URL).filter(
            URL.custom_alias_key == short_code.lower()
        ).first()

    if not url:
        raise HTTPException(
            status_code=404,
            detail="Short URL not found."
        )

    return {
        "original_url": url.original_url,
        "short_code": url.short_code,
        "clicks": url.clicks,
        "is_custom": url.is_custom,
        "created_at": url.created_at
    }

