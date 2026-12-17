from fastapi import APIRouter, HTTPException, status

from app.core.database import SessionLocal
from app.models.job import Job
from app.services.job_parser import JobParser

router = APIRouter(prefix="/jobs")


from pydantic import BaseModel


class JobCreate(BaseModel):
    raw_text: str


@router.post("/add")
async def add_job_from_text(payload: JobCreate):
    """Add a job from raw text (Telegram message, email, etc.)"""
    db = SessionLocal()
    try:
        parser = JobParser()
        parsed = parser.parse_job_text(payload.raw_text)

        job = Job(**parsed)
        db.add(job)
        db.commit()
        db.refresh(job)
        return {
            "message": "Job added successfully",
            "job": {
                "id": job.id,
                "company_name": job.company_name,
                "job_title": job.job_title,
                "location": job.location,
                "experience_required": job.experience_required,
                "required_skills": job.required_skills,
                "application_link": job.application_link,
                "status": job.status,
            },
        }
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )
    finally:
        db.close()


@router.get("/")
async def list_jobs():
    db = SessionLocal()
    try:
        jobs = db.query(Job).all()
        return jobs
    finally:
        db.close()
