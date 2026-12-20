"""Database operations for candidates: save parsed data, search, profile, delete."""
import logging
import math
from dataclasses import dataclass, field
from pathlib import Path

from sqlalchemy import case, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.config import get_settings
from app.models import Candidate, CandidateSkill, Education, Resume, Skill, WorkExperience
from app.nlp.skill_extractor import canonical_skill
from app.schemas.resume import ParsedResume
from app.utils.errors import NotFoundError

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------------------
# Saving parsed resumes
# ---------------------------------------------------------------------------------------
def _get_or_create_skill(db: Session, name: str) -> Skill:
    skill = db.scalar(select(Skill).where(Skill.skill_name == name))
    if skill is None:
        skill = Skill(skill_name=name)
        db.add(skill)
        db.flush()
    return skill


def save_parsed_candidate(db: Session, resume: Resume, parsed: ParsedResume) -> Candidate:
    """Create (or update) the candidate for a parsed resume and link the resume to it.

    A candidate is matched first through the resume's existing link, then by email, so
    uploading a newer resume for the same person updates them instead of duplicating.
    """
    candidate = None
    if resume.candidate_id:
        candidate = db.get(Candidate, resume.candidate_id)
    if candidate is None and parsed.email:
        candidate = db.scalar(select(Candidate).where(Candidate.email == parsed.email))
    if candidate is None:
        candidate = Candidate()
        db.add(candidate)

    candidate.full_name = parsed.full_name
    candidate.email = parsed.email
    candidate.phone_number = parsed.phone_number
    candidate.location = parsed.location
    candidate.total_experience = parsed.total_experience_years
    candidate.current_company = parsed.current_company
    candidate.current_designation = parsed.current_designation

    # Replace child rows (delete-orphan cascade removes the old ones).
    candidate.education = [
        Education(degree=e.degree, university=e.university, graduation_year=e.graduation_year)
        for e in parsed.education
    ]
    candidate.experience = [
        WorkExperience(
            company_name=w.company_name, designation=w.designation, start_date=w.start_date,
            end_date=w.end_date, description=w.description,
        )
        for w in parsed.work_experience
    ]
    db.flush()
    candidate.skills = [
        CandidateSkill(skill_id=_get_or_create_skill(db, name).skill_id) for name in parsed.skills
    ]
    resume.candidate = candidate
    return candidate


# ---------------------------------------------------------------------------------------
# Search, list, profile, delete
# ---------------------------------------------------------------------------------------
MAX_PAGE_SIZE = 100


@dataclass
class CandidateFilters:
    """Everything a caller can filter on. Empty values are ignored."""

    skills: list[str] = field(default_factory=list)
    skill_match: str = "all"  # "all" = must have every skill, "any" = at least one
    min_skill_match: float | None = None  # minimum skill match percentage (0-100)
    min_experience: float | None = None
    max_experience: float | None = None
    education: str | None = None  # matches degree or university
    company: str | None = None  # current company
    designation: str | None = None  # current designation
    location: str | None = None
    keywords: list[str] = field(default_factory=list)  # every keyword must match somewhere


def _like(value: str) -> str:
    """Build a LIKE pattern, escaping % and _ so user input is treated as plain text."""
    escaped = value.strip().replace("\\", "\\\\")
    for wildcard in ("%", "_", "["):  # "[" is also a wildcard in SQL Server
        escaped = escaped.replace(wildcard, "\\" + wildcard)
    return f"%{escaped}%"


def _nulls_last(column):
    """Sort NULLs after real values. Works on SQL Server, which has no NULLS LAST."""
    return case((column.is_(None), 1), else_=0)


def _contains(column, value: str):
    return column.ilike(_like(value), escape="\\")


def normalize_skills(raw: list[str]) -> list[str]:
    """Split "C#,dotnet" style input, map aliases to canonical names, remove duplicates."""
    names: dict[str, str] = {}
    for item in raw:
        for part in item.split(","):
            if part.strip():
                canonical = canonical_skill(part)
                names.setdefault(canonical.lower(), canonical)
    return list(names.values())


def search_candidates(
    db: Session,
    filters: CandidateFilters,
    sort_by: str | None = None,
    descending: bool = True,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[tuple[Candidate, float | None]], int]:
    """Return ([(candidate, skill_match_percentage)], total_count) for one page.

    The query is built step by step; every user value goes through SQLAlchemy bound
    parameters, so SQL injection is not possible.
    """
    page = max(page, 1)
    page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
    wanted = normalize_skills(filters.skills)

    stmt = select(Candidate)
    matched = None
    if wanted:
        # Sub-query: for each candidate, how many of the requested skills they have.
        counts = (
            select(CandidateSkill.candidate_id, func.count().label("matched"))
            .join(Skill, Skill.skill_id == CandidateSkill.skill_id)
            .where(func.lower(Skill.skill_name).in_([w.lower() for w in wanted]))
            .group_by(CandidateSkill.candidate_id)
            .subquery()
        )
        matched = func.coalesce(counts.c.matched, 0)
        stmt = stmt.outerjoin(counts, counts.c.candidate_id == Candidate.candidate_id)
        min_needed = len(wanted) if filters.skill_match == "all" else 1
        stmt = stmt.where(matched >= min_needed)
        if filters.min_skill_match is not None:
            stmt = stmt.where(matched * 100.0 / len(wanted) >= filters.min_skill_match)

    if filters.min_experience is not None:
        stmt = stmt.where(Candidate.total_experience >= filters.min_experience)
    if filters.max_experience is not None:
        stmt = stmt.where(Candidate.total_experience <= filters.max_experience)
    if filters.company:
        stmt = stmt.where(_contains(Candidate.current_company, filters.company))
    if filters.designation:
        stmt = stmt.where(_contains(Candidate.current_designation, filters.designation))
    if filters.location:
        stmt = stmt.where(_contains(Candidate.location, filters.location))
    if filters.education:
        stmt = stmt.where(Candidate.education.any(or_(
            _contains(Education.degree, filters.education),
            _contains(Education.university, filters.education),
        )))
    for keyword in filters.keywords:
        stmt = stmt.where(or_(
            _contains(Candidate.full_name, keyword),
            _contains(Candidate.current_designation, keyword),
            _contains(Candidate.current_company, keyword),
            _contains(Candidate.location, keyword),
            Candidate.skills.any(CandidateSkill.skill.has(_contains(Skill.skill_name, keyword))),
        ))

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0

    if sort_by is None:
        sort_by = "skill_match" if wanted else "candidate_id"
    direction = (lambda c: c.desc()) if descending else (lambda c: c.asc())
    if sort_by == "skill_match" and matched is not None:
        order = [direction(matched), Candidate.candidate_id.asc()]
    elif sort_by == "experience":
        order = [_nulls_last(Candidate.total_experience), direction(Candidate.total_experience),
                 Candidate.candidate_id.asc()]
    elif sort_by == "name":
        name = func.lower(Candidate.full_name)
        order = [_nulls_last(name), direction(name), Candidate.candidate_id.asc()]
    else:
        order = [direction(Candidate.candidate_id)]

    page_stmt = stmt.options(selectinload(Candidate.skills).selectinload(CandidateSkill.skill))
    if matched is not None:
        page_stmt = page_stmt.add_columns(matched.label("matched_count"))
    page_stmt = page_stmt.order_by(*order).offset((page - 1) * page_size).limit(page_size)

    if matched is not None:
        results = [
            (candidate, round(count * 100.0 / len(wanted), 1))
            for candidate, count in db.execute(page_stmt).all()
        ]
    else:
        results = [(candidate, None) for candidate in db.scalars(page_stmt).all()]
    return results, total


def page_count(total: int, page_size: int) -> int:
    page_size = min(max(page_size, 1), MAX_PAGE_SIZE)
    return math.ceil(total / page_size) if total else 0


def get_candidate(db: Session, candidate_id: int) -> Candidate:
    """Load a candidate with every related table. Raises NotFoundError (HTTP 404)."""
    candidate = db.scalar(
        select(Candidate)
        .where(Candidate.candidate_id == candidate_id)
        .options(
            selectinload(Candidate.skills).selectinload(CandidateSkill.skill),
            selectinload(Candidate.education),
            selectinload(Candidate.experience),
            selectinload(Candidate.resumes),
        )
    )
    if candidate is None:
        raise NotFoundError(f"Candidate {candidate_id} not found.")
    return candidate


def delete_candidate(db: Session, candidate_id: int) -> None:
    """Delete a candidate, all their rows, and their stored resume files."""
    candidate = get_candidate(db, candidate_id)
    stored_files = [Path(r.file_path).name for r in candidate.resumes]
    db.delete(candidate)  # cascades to education, experience, skill links and resumes
    db.commit()
    storage = get_settings().storage_dir
    for name in stored_files:  # delete files only after the database commit succeeded
        try:
            (storage / name).unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not delete a stored file of deleted candidate %s", candidate_id)
    logger.info("Deleted candidate %s", candidate_id)
