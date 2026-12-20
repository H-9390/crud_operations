"""Business logic for uploading and parsing resumes."""
import logging
import uuid
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Resume
from app.schemas.resume import ParsedResume
from app.services import candidate_service
from app.services.resume_parser import ResumeParser
from app.services.text_extractor import extract_text
from app.utils.errors import DuplicateResumeError, InvalidFileError, NotFoundError
from app.utils.file_validation import sha256_of, validate_upload

logger = logging.getLogger(__name__)


def upload_resume(db: Session, filename: str, content: bytes) -> Resume:
    settings = get_settings()
    ext = validate_upload(filename, content, settings.max_upload_bytes)

    file_hash = sha256_of(content)
    existing = db.scalar(select(Resume).where(Resume.file_hash == file_hash))
    if existing:
        raise DuplicateResumeError(f"This resume was already uploaded (resume_id={existing.resume_id}).")

    extract_text(content, ext)  # raises for corrupted / empty / password-protected files

    # Store under a random name so the user-supplied name can never touch the file system.
    stored_name = f"{uuid.uuid4().hex}{ext}"
    settings.storage_dir.mkdir(parents=True, exist_ok=True)
    path = settings.storage_dir / stored_name
    path.write_bytes(content)

    resume = Resume(
        file_name=Path(filename).name[:255], file_path=stored_name, file_hash=file_hash,
        parsing_status="uploaded",
    )
    db.add(resume)
    try:
        db.commit()
    except IntegrityError:  # two identical uploads raced each other
        db.rollback()
        path.unlink(missing_ok=True)
        raise DuplicateResumeError("This resume was already uploaded.")
    logger.info("Stored resume %s as %s", resume.resume_id, stored_name)
    return resume


def parse_resume(db: Session, resume_id: int, parser: ResumeParser) -> tuple[Resume, ParsedResume]:
    resume = db.get(Resume, resume_id)
    if resume is None:
        raise NotFoundError(f"Resume {resume_id} not found.")

    path = get_settings().storage_dir / Path(resume.file_path).name  # .name blocks path tricks
    if not path.is_file():
        resume.parsing_status = "failed"
        db.commit()
        raise InvalidFileError("The stored file for this resume is missing.")

    try:
        text = extract_text(path.read_bytes(), path.suffix.lower())
        parsed = parser.parse(text)
        candidate_service.save_parsed_candidate(db, resume, parsed)
        resume.parsing_status = "parsed"
        resume.extraction_confidence = parsed.extraction_confidence
        db.commit()
    except Exception:
        db.rollback()
        resume = db.get(Resume, resume_id)
        resume.parsing_status = "failed"
        db.commit()
        raise
    return resume, parsed
