from datetime import datetime
from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text, JSON, ForeignKey

from app.core.database import Base


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, index=True)
    source = Column(String(100), nullable=False)  # "telegram", "company_website", "manual"
    company_name = Column(String(255), nullable=False)
    job_title = Column(String(255), nullable=False)
    location = Column(String(255), nullable=True)
    experience_required = Column(String(100), nullable=True)  # "Fresher", "0-2 years", etc.
    job_description = Column(Text, nullable=True)
    required_skills = Column(JSON, nullable=True)
    application_link = Column(String(1000), nullable=True)
    application_deadline = Column(String(100), nullable=True)
    match_percentage = Column(Integer, nullable=True)
    resume_match_notes = Column(Text, nullable=True)
    status = Column(String(50), default="discovered")  # discovered, matched, applied, rejected
    customized_resume_path = Column(String(500), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
