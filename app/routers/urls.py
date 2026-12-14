
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import URLCreate
from app.services.url_service import create_short_url

router = APIRouter()


@router.post("/api/shorten")
def shorten_url(
    payload: URLCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    new_url = create_short_url(
        original_url=str(payload.original_url),
        custom_alias=payload.custom_alias,
        db=db
    )

    base_url = str(request.base_url).rstrip("/")

    return {
        "original_url": new_url.original_url,
        "short_code": new_url.short_code,
        "short_url": f"{base_url}/{new_url.short_code}",
        "is_custom": new_url.is_custom
    }
