
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.database import engine, Base
from app.routers import urls, stats, auth, users, admin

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


app.include_router(stats.router)
app.include_router(urls.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(admin.router)
