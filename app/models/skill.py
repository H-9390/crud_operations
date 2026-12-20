"""Skill lookup table and the many-to-many link to candidates."""
from sqlalchemy import ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Skill(Base):
    __tablename__ = "skills"

    skill_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    skill_name: Mapped[str] = mapped_column(String(80), unique=True, index=True)

    candidates: Mapped[list["CandidateSkill"]] = relationship(back_populates="skill")


class CandidateSkill(Base):
    __tablename__ = "candidate_skills"

    # Composite primary key = a candidate can have a given skill only once.
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.candidate_id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[int] = mapped_column(
        ForeignKey("skills.skill_id", ondelete="CASCADE"), primary_key=True, index=True
    )

    candidate: Mapped["Candidate"] = relationship(back_populates="skills")  # noqa: F821
    skill: Mapped[Skill] = relationship(back_populates="candidates")
