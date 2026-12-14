
from pathlib import Path

from fastapi import FastAPI, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from sqlalchemy.orm import Session
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.database import engine, Base, get_db
from app.models import URL, CodeCounter
from app.schemas import URLCreate
from app.utils import encode_base62, normalize_alias

import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# --------------------------------------------------
# Application Configuration
# --------------------------------------------------

Base.metadata.create_all(bind=engine)

app = FastAPI(title="URL Shortener API")

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

app.mount(
    "/static",
    StaticFiles(directory=FRONTEND_DIR),
    name="static"
)


@app.get("/")
def home():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.post("/api/shorten")
def shorten_url(
    payload: URLCreate,
    request: Request,
    db: Session = Depends(get_db)
):
    try:

        if payload.custom_alias:

            try:
                alias = normalize_alias(payload.custom_alias)
            except ValueError as error:
                raise HTTPException(
                    status_code=400,
                    detail=str(error)
                )

            # Check case-insensitive collisions
            existing = db.query(URL).filter(
                func.lower(URL.short_code) == alias
            ).first()

            if existing:
                raise HTTPException(
                    status_code=409,
                    detail="This alias is already in use."
                )

            new_url = URL(
                original_url=str(payload.original_url),
                short_code=alias,
                custom_alias_key=alias,
                is_custom=True
            )

        # Automatic Base62 code
        else:

            counter = CodeCounter()
            db.add(counter)
            db.flush()

            code = encode_base62(counter.id)

            # Avoid custom alias collisions
            while db.query(URL).filter(
                URL.custom_alias_key == code.lower()
            ).first():

                counter = CodeCounter()
                db.add(counter)
                db.flush()

                code = encode_base62(counter.id)

            new_url = URL(
                original_url=str(payload.original_url),
                short_code=code,
                custom_alias_key=None,
                is_custom=False
            )

        db.add(new_url)
        db.commit()
        db.refresh(new_url)

        base_url = str(request.base_url).rstrip("/")

        return {
            "original_url": new_url.original_url,
            "short_code": new_url.short_code,
            "short_url": f"{base_url}/{new_url.short_code}",
            "is_custom": new_url.is_custom
        }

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
        logger.exception("Error while shortening URL")

        raise HTTPException(
            status_code=500,
            detail="Something went wrong."
        )


@app.get("/api/stats/{short_code}")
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



@app.get("/{short_code}")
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

    url.clicks += 1
    db.commit()

    return RedirectResponse(
        url=url.original_url,
        status_code=302
    )