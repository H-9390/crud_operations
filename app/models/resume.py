"""Resume file records."""
from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    """Current UTC time without tzinfo (SQL Server DATETIME has no time zone)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Resume(Base):
    __tablename__ = "resumes"

    resume_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # NULL until the resume is parsed and a candidate is created.
    candidate_id: Mapped[int | None] = mapped_column(
        ForeignKey("candidates.candidate_id", ondelete="CASCADE"), index=True
    )
    file_name: Mapped[str] = mapped_column(String(255))  # original name, display only
    file_path: Mapped[str] = mapped_column(String(500))  # random name on disk
    file_hash: Mapped[str] = mapped_column(String(64), unique=True)  # SHA-256, blocks duplicates
    uploaded_date: Mapped[datetime] = mapped_column(DateTime, default=_utcnow)  # stored as UTC
    parsing_status: Mapped[str] = mapped_column(String(20), default="uploaded", index=True)
    extraction_confidence: Mapped[float | None] = mapped_column(Float)

    candidate: Mapped["Candidate | None"] = relationship(back_populates="resumes")  # noqa: F821
