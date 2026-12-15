
from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from datetime import datetime

from fastapi import HTTPException

from app.models import URL, CodeCounter, User
from app.utils import encode_base62, normalize_alias

def create_short_url(original_url: str, custom_alias: str | None, db: Session, user: User | None = None, expires_at: datetime | None = None):
    try:
        if custom_alias:
            try:
                alias = normalize_alias(custom_alias)
            except ValueError as error:
                raise HTTPException(status_code=400, detail=str(error))

            existing = db.query(URL).filter(
                func.lower(URL.short_code) == alias
            ).first()

            if existing:
                raise HTTPException(
                    status_code=409,
                    detail="This alias is already in use."
                )

            new_url = URL(
                original_url=original_url,
                short_code=alias,
                custom_alias_key=alias,
                is_custom=True,
                user_id = user.id if user else None,
                expires_at = expires_at
            )

        else:
            counter = CodeCounter()
            db.add(counter)
            db.flush()

            code = encode_base62(counter.id)

            while db.query(URL).filter(
                URL.custom_alias_key == code.lower()
            ).first():

                counter = CodeCounter()
                db.add(counter)
                db.flush()

                code = encode_base62(counter.id)

            new_url = URL(
                original_url=original_url,
                short_code=code,
                custom_alias_key=None,
                is_custom=False,
                user_id= user.id if user else None,
                expires_at = expires_at
            )

        db.add(new_url)
        db.commit()
        db.refresh(new_url)

        return new_url

    except HTTPException:
        db.rollback()
        raise

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Short code already exists."
        )

    except Exception:
        db.rollback()
        raise
