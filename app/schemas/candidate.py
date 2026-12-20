"""Pydantic models for candidate list, search and profile responses."""
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class CandidateSummary(BaseModel):
    """Compact row used by list and search. Contains no email or phone number."""

    candidate_id: int
    full_name: str | None = None
    location: str | None = None
    total_experience: float | None = None
    current_company: str | None = None
    current_designation: str | None = None
    skills: list[str] = []
    skill_match_percentage: float | None = None  # only set when searching by skills


class CandidateList(BaseModel):
    items: list[CandidateSummary]
    total: int
    page: int
    page_size: int
    pages: int


class EducationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    degree: str | None = None
    university: str | None = None
    graduation_year: int | None = None


class ExperienceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    company_name: str | None = None
    designation: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    description: str | None = None


class ResumeOut(BaseModel):
    """Resume metadata. The stored file path is never exposed."""

    model_config = ConfigDict(from_attributes=True)

    resume_id: int
    file_name: str
    uploaded_date: datetime
    parsing_status: str
    extraction_confidence: float | None = None


class CandidateProfile(BaseModel):
    """Full profile. This is the only candidate response that includes contact details."""

    candidate_id: int
    full_name: str | None = None
    email: str | None = None
    phone_number: str | None = None
    location: str | None = None
    total_experience: float | None = None
    current_company: str | None = None
    current_designation: str | None = None
    skills: list[str] = []
    education: list[EducationOut] = []
    experience: list[ExperienceOut] = []
    resumes: list[ResumeOut] = []
