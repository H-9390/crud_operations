"""Importing every model here registers them with SQLAlchemy and Alembic."""
from app.models.candidate import Candidate, Education, WorkExperience
from app.models.resume import Resume
from app.models.skill import CandidateSkill, Skill

__all__ = ["Candidate", "Education", "WorkExperience", "Resume", "Skill", "CandidateSkill"]
