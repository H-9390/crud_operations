"""HTTP endpoints for candidates: list, search, profile, match and delete."""
from datetime import date
from enum import Enum

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.candidate import CandidateList, CandidateProfile, CandidateSummary
from app.schemas.matching import MatchRequest, MatchResponse
from app.services import candidate_service, matching_service
from app.services.candidate_service import CandidateFilters

router = APIRouter(prefix="/api/candidates", tags=["Candidates"])


class SortBy(str, Enum):
    experience = "experience"
    name = "name"
    skill_match = "skill_match"
    candidate_id = "candidate_id"


class Order(str, Enum):
    asc = "asc"
    desc = "desc"


class SkillMode(str, Enum):
    all = "all"
    any = "any"


def _summary(candidate, match_percentage) -> CandidateSummary:
    return CandidateSummary(
        candidate_id=candidate.candidate_id,
        full_name=candidate.full_name,
        location=candidate.location,
        total_experience=candidate.total_experience,
        current_company=candidate.current_company,
        current_designation=candidate.current_designation,
        skills=sorted((cs.skill.skill_name for cs in candidate.skills), key=str.lower),
        skill_match_percentage=match_percentage,
    )


def _run_search(db: Session, filters: CandidateFilters, sort_by, order, page, page_size) -> CandidateList:
    rows, total = candidate_service.search_candidates(
        db, filters, sort_by.value if sort_by else None, order == Order.desc, page, page_size
    )
    return CandidateList(
        items=[_summary(c, pct) for c, pct in rows],
        total=total, page=page, page_size=page_size,
        pages=candidate_service.page_count(total, page_size),
    )


@router.get("/search", response_model=CandidateList)
def search_candidates(
    skills: list[str] | None = Query(None, description="Repeat or comma-separate: skills=C%23&skills=.NET (encode # as %23)"),
    skill_match: SkillMode = Query(SkillMode.all, description="'all' needs every skill, 'any' needs at least one"),
    min_skill_match: float | None = Query(None, ge=0, le=100, description="Minimum skill match percentage"),
    min_experience: float | None = Query(None, ge=0, le=60),
    max_experience: float | None = Query(None, ge=0, le=60),
    education: str | None = Query(None, max_length=100, description="Degree or university"),
    company: str | None = Query(None, max_length=100, description="Current company"),
    designation: str | None = Query(None, max_length=100, description="Current designation"),
    location: str | None = Query(None, max_length=100),
    q: str | None = Query(None, max_length=200, description="Keywords separated by spaces or commas; all must match"),
    sort_by: SortBy | None = Query(None, description="Defaults to skill_match when skills are given"),
    order: Order = Order.desc,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Find candidates, e.g. 5+ years, C# and .NET and Angular, in Hyderabad."""
    filters = CandidateFilters(
        skills=skills or [], skill_match=skill_match.value, min_skill_match=min_skill_match,
        min_experience=min_experience, max_experience=max_experience, education=education,
        company=company, designation=designation, location=location,
        keywords=[k for k in (q or "").replace(",", " ").split() if k][:10],
    )
    return _run_search(db, filters, sort_by, order, page, page_size)


@router.get("", response_model=CandidateList)
def list_candidates(
    sort_by: SortBy | None = None,
    order: Order = Order.desc,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List all candidates (paginated). Contact details are not included."""
    return _run_search(db, CandidateFilters(), sort_by, order, page, page_size)


@router.post("/match", response_model=MatchResponse)
def match_candidate(request: MatchRequest, db: Session = Depends(get_db)):
    """Score one candidate against a job description. An automated aid, not a hiring decision."""
    candidate = candidate_service.get_candidate(db, request.candidate_id)
    return matching_service.match_candidate(candidate, request.job_description)


@router.get("/{candidate_id}", response_model=CandidateProfile)
def get_candidate(candidate_id: int, db: Session = Depends(get_db)):
    """Full candidate profile, including contact details."""
    c = candidate_service.get_candidate(db, candidate_id)
    return CandidateProfile(
        candidate_id=c.candidate_id, full_name=c.full_name, email=c.email,
        phone_number=c.phone_number, location=c.location, total_experience=c.total_experience,
        current_company=c.current_company, current_designation=c.current_designation,
        skills=sorted((cs.skill.skill_name for cs in c.skills), key=str.lower),
        education=c.education,
        experience=sorted(c.experience, key=lambda e: e.start_date or date.min, reverse=True),
        resumes=c.resumes,
    )


@router.delete("/{candidate_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_candidate(candidate_id: int, db: Session = Depends(get_db)):
    """Permanently delete a candidate, their data and their stored resume files."""
    candidate_service.delete_candidate(db, candidate_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
