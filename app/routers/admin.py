
from datetime import datetime, timezone, timedelta, date

from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session, joinedload
from sqlalchemy import func

from app.database import get_db
from app.models import User, URL
from app.core.dependencies import get_current_admin
from app.schemas import URLTrendsResponse, InactiveUsersResponse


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
    

@router.get("/top-urls")
def get_top_urls(
    limit: int = Query(default=10, ge=1, le=100),
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin)
):
    urls = (
        db.query(URL)
        .options(joinedload(URL.user))
        .order_by(URL.clicks.desc(), URL.created_at.desc())
        .limit(limit)
        .all()
    )

    return [
        {
            "url_id": url.id,
            "original_url": url.original_url,
            "short_code": url.short_code,
            "clicks": url.clicks,
            "is_custom": url.is_custom,
            "owner": url.user.email if url.user else "Anonymous",
            "created_at": url.created_at
        }
        for url in urls
    ]


@router.get("/user-activity")
def get_user_activity(
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin)
):
    activity = (
        db.query(
            User.id.label("user_id"),
            User.email,
            User.created_at.label("account_created_at"),
            func.count(URL.id).label("total_urls"),
            func.coalesce(func.sum(URL.clicks), 0).label("total_clicks"),
            func.max(URL.created_at).label("last_url_created_at")
        )
        .outerjoin(URL, User.id == URL.user_id)
        .group_by(User.id)
        .order_by(func.max(URL.created_at).desc())
        .all()
    )
    
    return [
        {
            "user_id": user.user_id,
            "email": user.email,
            "account_created_at": user.account_created_at,
            "total_urls": user.total_urls,
            "total_clicks": user.total_clicks,
            "last_url_created_at": user.last_url_created_at
        }
        for user in activity
    ]
    
@router.get("/url-trends", response_model=URLTrendsResponse)
def get_url_trends(
    start_date: date,
    end_date: date,
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin)
):
    if start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="start_date cannot be after end_date"
        )

    results = (
        db.query(
            func.date(URL.created_at).label("date"),
            func.count(URL.id).label("count")
        )
        .filter(
            func.date(URL.created_at) >= start_date.isoformat(),
            func.date(URL.created_at) <= end_date.isoformat()
        )
        .group_by(func.date(URL.created_at))
        .all()
    )

    daily_counts = {
        str(row.date): row.count
        for row in results
    }

    daily_trends = []
    current_date = start_date

    while current_date <= end_date:
        daily_trends.append({
            "date": current_date,
            "count": daily_counts.get(current_date.isoformat(), 0)
        })
        current_date += timedelta(days=1)

    return {
        "start_date": start_date,
        "end_date": end_date,
        "total_urls_created": sum(item["count"] for item in daily_trends),
        "daily_trends": daily_trends
    }

@router.get(
    "/inactive-users",
    response_model=InactiveUsersResponse
)
def get_inactive_users(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_admin: User = Depends(get_current_admin)
):
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=days)

    results = (
        db.query(
            User.id.label("user_id"),
            User.email,
            func.max(URL.created_at).label("last_url_created_at"),
            func.count(URL.id).label("total_urls")
        )
        .outerjoin(URL, URL.user_id == User.id)
        .group_by(User.id, User.email)
        .having(
            (func.max(URL.created_at) < cutoff_date)
            | (func.max(URL.created_at).is_(None))
        )
        .order_by(func.max(URL.created_at).asc())
        .all()
    )

    inactive_users = [
        {
            "user_id": row.user_id,
            "email": row.email,
            "last_url_created_at": row.last_url_created_at,
            "total_urls": row.total_urls
        }
        for row in results
    ]

    return {
        "inactive_period_days": days,
        "total_inactive_users": len(inactive_users),
        "inactive_users": inactive_users
    }