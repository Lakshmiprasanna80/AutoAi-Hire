import os
import shutil
import tempfile
from typing import Any

from fastapi import APIRouter, File, HTTPException, UploadFile, status

from app.core.database import SessionLocal
from app.models.profile import UserProfile
from app.services.resume_parser import ResumeParser

router = APIRouter()


@router.post("/upload-resume", response_model=dict)
async def upload_resume(file: UploadFile = File(...)) -> Any:
    """Upload a resume (PDF or DOCX) and extract a structured profile using Gemini."""
    allowed = {".pdf", ".docx"}
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in allowed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only PDF/DOCX files supported. Got: {ext}",
        )

    # Save uploaded file to a temp location
    with tempfile.NamedTemporaryFile(delete=False, suffix=ext) as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = tmp.name

    try:
        parser = ResumeParser()
        profile = parser.parse_file(tmp_path)

        # Persist to DB
        db = SessionLocal()
        try:
            db_profile = UserProfile(**profile)
            db.add(db_profile)
            db.commit()
            db.refresh(db_profile)
            return {
                "message": "Resume parsed successfully",
                "profile": {
                    "id": db_profile.id,
                    "name": db_profile.name,
                    "headline": db_profile.headline,
                    "email": db_profile.email,
                    "experience_level": db_profile.experience_level,
                    "skills": db_profile.skills,
                },
            }
        finally:
            db.close()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        )
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


@router.get("/profiles", response_model=list)
async def list_profiles() -> Any:
    db = SessionLocal()
    try:
        profiles = db.query(UserProfile).all()
        return profiles
    finally:
        db.close()
