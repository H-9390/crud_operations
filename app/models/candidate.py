"""Candidate, Education and WorkExperience tables."""
from datetime import date

from sqlalchemy import Date, Float, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class Candidate(Base):
    __tablename__ = "candidates"

    candidate_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    full_name: Mapped[str | None] = mapped_column(String(150))
    email: Mapped[str | None] = mapped_column(String(254))  # dedupe key, see unique index below
    phone_number: Mapped[str | None] = mapped_column(String(30))
    location: Mapped[str | None] = mapped_column(String(150))
    total_experience: Mapped[float | None] = mapped_column(Float)  # in years
    current_company: Mapped[str | None] = mapped_column(String(150))
    current_designation: Mapped[str | None] = mapped_column(String(150))

    education: Mapped[list["Education"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    experience: Mapped[list["WorkExperience"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    skills: Mapped[list["CandidateSkill"]] = relationship(
        back_populates="candidate", cascade="all, delete-orphan"
    )
    resumes: Mapped[list["Resume"]] = relationship(  # noqa: F821
        back_populates="candidate", cascade="all, delete-orphan"
    )

    __table_args__ = (
        # SQL Server allows only ONE NULL in a normal unique constraint, so email is unique
        # only where it is present. Candidates without an email can still be saved.
        Index("uq_candidates_email", "email", unique=True,
              mssql_where=text("email IS NOT NULL"), sqlite_where=text("email IS NOT NULL")),
        Index("ix_candidates_location", "location"),
        Index("ix_candidates_total_experience", "total_experience"),
        Index("ix_candidates_current_company", "current_company"),
    )


class Education(Base):
    __tablename__ = "education"

    education_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.candidate_id", ondelete="CASCADE"), index=True
    )
    degree: Mapped[str | None] = mapped_column(String(150))
    university: Mapped[str | None] = mapped_column(String(200))
    graduation_year: Mapped[int | None] = mapped_column(Integer)

    candidate: Mapped[Candidate] = relationship(back_populates="education")


class WorkExperience(Base):
    __tablename__ = "work_experience"

    experience_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    candidate_id: Mapped[int] = mapped_column(
        ForeignKey("candidates.candidate_id", ondelete="CASCADE"), index=True
    )
    company_name: Mapped[str | None] = mapped_column(String(150))
    designation: Mapped[str | None] = mapped_column(String(150))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)  # NULL means "current job"
    description: Mapped[str | None] = mapped_column(Text)

    candidate: Mapped[Candidate] = relationship(back_populates="experience")
