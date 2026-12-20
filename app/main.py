import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import resume, jobs, match, daily, status
from app.services import scheduler
from app.core.config import settings
from app.core.database import Base, engine
from app.models.profile import UserProfile  # noqa: F401 - registers table

Base.metadata.create_all(bind=engine)

STATIC_DIR = os.path.join(os.path.dirname(__file__), "static")


@asynccontextmanager
async def lifespan(_: FastAPI):
    scheduler.start()
    yield
    scheduler.stop()


app = FastAPI(title=settings.APP_NAME, version="0.1.0", lifespan=lifespan)

app.include_router(resume.router, prefix="/api/v1")
app.include_router(jobs.router, prefix="/api/v1")
app.include_router(match.router, prefix="/api/v1")
app.include_router(daily.router, prefix="/api/v1")
app.include_router(status.router, prefix="/api/v1")

@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
async def index():
    return FileResponse(os.path.join(STATIC_DIR, "index.html"))


@app.api_route("/health", methods=["GET", "HEAD"], include_in_schema=False)
async def health():
    return {"service": settings.APP_NAME, "status": "running"}


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
