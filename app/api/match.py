from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel

from app.core.database import SessionLocal
from app.models.job import Job
from app.models.profile import UserProfile
from app.services.job_matcher import JobMatcher

router = APIRouter(prefix="/match")


class MatchRequest(BaseModel):
    job_id: int


@router.post("/job")
async def match_job(payload: MatchRequest):
    """Match a specific job against the active resume profile."""
    db = SessionLocal()
    try:
        profile = db.query(UserProfile).filter(UserProfile.is_active == True).first()
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active resume profile found. Please upload your resume first.",
            )

        job = db.query(Job).filter(Job.id == payload.job_id).first()
        if not job:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Job not found.",
            )

        matcher = JobMatcher()

        resume_profile = {
            "name": profile.name,
            "headline": profile.headline,
            "experience_years": profile.experience_years,
            "experience_level": profile.experience_level,
            "skills": profile.skills,
            "experience": profile.experience,
            "projects": profile.projects,
            "education": profile.education,
            "certifications": profile.certifications,
        }

        job_details = {
            "company_name": job.company_name,
            "job_title": job.job_title,
            "location": job.location,
            "experience_required": job.experience_required,
            "job_description": job.job_description,
            "required_skills": job.required_skills,
        }

        match_result = matcher.match_resume_to_job(resume_profile, job_details)

        # Update job with match results
        job.match_percentage = match_result.get("match_percentage")
        job.resume_match_notes = match_result.get("match_notes")
        db.commit()

        return {
            "job_id": job.id,
            "company_name": job.company_name,
            "job_title": job.job_title,
            "match_percentage": match_result.get("match_percentage"),
            "match_level": match_result.get("match_level"),
            "matching_skills": match_result.get("matching_skills"),
            "missing_skills": match_result.get("missing_skills"),
            "match_notes": match_result.get("match_notes"),
            "is_eligible": match_result.get("is_eligible"),
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )
    finally:
        db.close()


@router.post("/all")
async def match_all_jobs():
    """Match all discovered jobs against the active resume profile."""
    db = SessionLocal()
    try:
        profile = db.query(UserProfile).filter(UserProfile.is_active == True).first()
        if not profile:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="No active resume profile found. Please upload your resume first.",
            )

        jobs = db.query(Job).all()
        if not jobs:
            return {"message": "No jobs found.", "results": []}

        matcher = JobMatcher()
        resume_profile = {
            "name": profile.name,
            "headline": profile.headline,
            "experience_years": profile.experience_years,
            "experience_level": profile.experience_level,
            "skills": profile.skills,
            "experience": profile.experience,
            "projects": profile.projects,
            "education": profile.education,
            "certifications": profile.certifications,
        }

        results = []
        for job in jobs:
            job_details = {
                "company_name": job.company_name,
                "job_title": job.job_title,
                "location": job.location,
                "experience_required": job.experience_required,
                "job_description": job.job_description,
                "required_skills": job.required_skills,
            }

            match_result = matcher.match_resume_to_job(resume_profile, job_details)

            job.match_percentage = match_result.get("match_percentage")
            job.resume_match_notes = match_result.get("match_notes")
            db.add(job)

            results.append({
                "job_id": job.id,
                "company_name": job.company_name,
                "job_title": job.job_title,
                "match_percentage": match_result.get("match_percentage"),
                "match_level": match_result.get("match_level"),
                "is_eligible": match_result.get("is_eligible"),
                "match_notes": match_result.get("match_notes"),
            })

        db.commit()
        return {
            "message": f"Matched {len(results)} jobs.",
            "results": results,
        }
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )
    finally:
        db.close()
