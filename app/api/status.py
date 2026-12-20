import os

from fastapi import APIRouter

from app.core.config import settings
from app.core.database import SessionLocal
from app.models.job import Job
from app.models.profile import UserProfile
from app.services import scheduler

router = APIRouter(prefix="/status")


@router.get("")
async def status():
    db = SessionLocal()
    try:
        profile = db.query(UserProfile).filter(UserProfile.is_active == True).first()  # noqa: E712
        jobs = db.query(Job).count()
        matches = db.query(Job).filter(Job.match_percentage >= settings.MIN_MATCH_FOR_RESUME).count()
    finally:
        db.close()
    return {
        "profile": {"name": profile.name, "headline": profile.headline, "email": profile.email} if profile else None,
        "jobs": jobs,
        "matching_jobs": matches,
        "min_match": settings.MIN_MATCH_FOR_RESUME,
        "email": {
            "configured": bool(settings.REPORT_EMAIL_TO and settings.GMAIL_ADDRESS and settings.GMAIL_APP_PASSWORD),
            "to": settings.REPORT_EMAIL_TO or None,
        },
        "telegram": {
            "configured": bool(settings.TELEGRAM_API_ID and settings.TELEGRAM_API_HASH),
            "session": bool(os.getenv("TELEGRAM_SESSION_STRING") or os.path.exists("autohire_session.session")),
        },
        "schedule": {
            "time": f"{settings.DAILY_RUN_HOUR:02d}:{settings.DAILY_RUN_MINUTE:02d}",
            "timezone": settings.TIMEZONE,
            "next_run": scheduler.next_run_time(),
        },
        "last_run": scheduler.last_run,
        "trigger_secret_required": bool(os.getenv("DAILY_TRIGGER_SECRET")),
    }
