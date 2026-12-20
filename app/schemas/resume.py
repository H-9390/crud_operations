"""Pydantic models: what the API accepts and returns for resumes."""
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field


class ParsedEducation(BaseModel):
    degree: str | None = None
    university: str | None = None
    graduation_year: int | None = None


class ParsedExperience(BaseModel):
    company_name: str | None = None
    designation: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    is_current: bool = False
    description: str | None = None


class ParsedResume(BaseModel):
    """Structured result of parsing one resume."""

    full_name: str | None = None
    email: str | None = None
    phone_number: str | None = None
    location: str | None = None
    skills: list[str] = []
    education: list[ParsedEducation] = []
    degrees: list[str] = []
    universities: list[str] = []
    total_experience_years: float | None = None
    current_company: str | None = None
    current_designation: str | None = None
    previous_companies: list[str] = []
    previous_roles: list[str] = []
    work_experience: list[ParsedExperience] = []
    certifications: list[str] = []
    extraction_confidence: float = Field(0.0, ge=0, le=1)


class UploadResponse(BaseModel):
    """Upload result. Deliberately contains no personal data."""

    model_config = ConfigDict(from_attributes=True)

    resume_id: int
    file_name: str
    parsing_status: str
    uploaded_date: datetime
    message: str = "Resume uploaded. Call POST /api/resumes/parse to extract its data."


class ParseRequest(BaseModel):
    resume_id: int = Field(gt=0, description="Id returned by the upload endpoint")


class ParseResponse(BaseModel):
    resume_id: int
    candidate_id: int
    parsing_status: str
    data: ParsedResume
