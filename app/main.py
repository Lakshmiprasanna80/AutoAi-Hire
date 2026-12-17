from fastapi import FastAPI
from app.api import resume, jobs, match, daily
from app.core.config import settings
from app.core.database import Base, engine
from app.models.profile import UserProfile  # noqa: F401 - registers table

Base.metadata.create_all(bind=engine)

app = FastAPI(title=settings.APP_NAME, version="0.1.0")

app.include_router(resume.router, prefix="/api/v1")
app.include_router(jobs.router, prefix="/api/v1")
app.include_router(match.router, prefix="/api/v1")
app.include_router(daily.router, prefix="/api/v1")

@app.get("/")
async def root():
    return {"service": settings.APP_NAME, "status": "running"}