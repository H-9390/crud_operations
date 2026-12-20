"""Pydantic models for the job-description matching endpoint."""
from pydantic import BaseModel, Field

DISCLAIMER = (
    "This score is an automated screening aid based on keyword and rule matching. "
    "It is not a hiring decision and must be reviewed by a person."
)


class MatchRequest(BaseModel):
    candidate_id: int = Field(gt=0)
    job_description: str = Field(min_length=20, max_length=20000)


class ComponentScore(BaseModel):
    score: float | None = Field(None, description="0-100, or null if the job description does not state this requirement")
    weight: float = Field(description="Configured weight (0-1)")
    applied_weight: float = Field(description="Weight actually used after skipping unstated requirements")


class ScoreBreakdown(BaseModel):
    skills: ComponentScore
    experience: ComponentScore
    education: ComponentScore
    designation: ComponentScore


class ExperienceComparison(BaseModel):
    required_years: float | None = None
    candidate_years: float | None = None
    meets_requirement: bool | None = None


class EducationComparison(BaseModel):
    required_level: str | None = None
    candidate_level: str | None = None
    meets_requirement: bool | None = None


class DesignationComparison(BaseModel):
    job_title: str | None = None
    candidate_designation: str | None = None


class MatchResponse(BaseModel):
    candidate_id: int
    overall_match_percentage: float
    suitability: str
    summary: str
    matched_skills: list[str]
    missing_skills: list[str]
    breakdown: ScoreBreakdown
    experience_comparison: ExperienceComparison
    education_comparison: EducationComparison
    designation_comparison: DesignationComparison
    disclaimer: str = DISCLAIMER
