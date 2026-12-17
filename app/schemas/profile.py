from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, EmailStr, Field


class Link(BaseModel):
    label: str
    url: str


class ExperienceItem(BaseModel):
    title: str
    company: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    technologies: List[str] = []
    description: List[str] = []


class ProjectItem(BaseModel):
    name: str
    technologies: List[str] = []
    year: Optional[str] = None
    description: List[str] = []


class EducationItem(BaseModel):
    degree: str
    institution: str
    graduated: Optional[str] = None
    cgpa: Optional[str] = None


class CertificationItem(BaseModel):
    name: str
    issuer: str
    year: Optional[str] = None


class UserProfileBase(BaseModel):
    name: Optional[str] = None
    headline: Optional[str] = None
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    summary: Optional[str] = None
    experience_years: Optional[int] = None
    experience_level: Optional[str] = None
    skills: Optional[Dict[str, List[str]]] = None
    experience: Optional[List[Dict[str, Any]]] = None
    projects: Optional[List[Dict[str, Any]]] = None
    education: Optional[List[Dict[str, Any]]] = None
    certifications: Optional[List[Dict[str, Any]]] = None
    links: Optional[List[Dict[str, str]]] = None
    raw_text: Optional[str] = None


class UserProfileCreate(UserProfileBase):
    pass


class UserProfileOut(UserProfileBase):
    id: int
    created_at: datetime
    updated_at: datetime
    is_active: bool

    class Config:
        from_attributes = True


class ParseResponse(BaseModel):
    profile: UserProfileOut
    message: str
