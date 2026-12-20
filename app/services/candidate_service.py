"""Database operations for candidates. (Search, list and delete are added in later steps.)"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Candidate, CandidateSkill, Education, Resume, Skill, WorkExperience
from app.schemas.resume import ParsedResume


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
