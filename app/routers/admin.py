
from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.database import get_db
from app.models import User, URL
from app.core.dependencies import get_current_admin


router = APIRouter(
    prefix="/api/admin",
    tags=["Admin"]
)


@router.get("/analytics")
def get_global_analytics(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin)
):
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    total_users = db.query(func.count(User.id)).scalar() or 0

    total_urls = db.query(func.count(URL.id)).scalar() or 0

    total_clicks = (
        db.query(func.coalesce(func.sum(URL.clicks), 0))
        .scalar()
    )

    expired_urls = db.query(func.count(URL.id)).filter(
        URL.expires_at.isnot(None),
        URL.expires_at <= now
    ).scalar() or 0

    custom_urls = db.query(func.count(URL.id)).filter(
        URL.is_custom.is_(True)
    ).scalar() or 0

    anonymous_urls = db.query(func.count(URL.id)).filter(
        URL.user_id.is_(None)
    ).scalar() or 0

    return {
        "total_users": total_users,
        "total_urls": total_urls,
        "total_clicks": total_clicks,
        "active_urls": total_urls - expired_urls,
        "expired_urls": expired_urls,
        "custom_urls": custom_urls,
        "anonymous_urls": anonymous_urls
    }
