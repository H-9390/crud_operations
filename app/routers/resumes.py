"""HTTP endpoints for resumes. Thin layer: validate input, call a service, return a schema."""
from functools import lru_cache

from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.nlp.entity_extractor import EntityExtractor, build_nlp
from app.nlp.skill_extractor import SkillExtractor
from app.schemas.resume import ParseRequest, ParseResponse, UploadResponse
from app.services import resume_service
from app.services.resume_parser import ResumeParser

router = APIRouter(prefix="/api/resumes", tags=["Resumes"])


@lru_cache
def get_resume_parser() -> ResumeParser:
    """Dependency. Loading spaCy is slow, so it is built once and reused."""
    nlp = build_nlp(get_settings().spacy_model)
    return ResumeParser(EntityExtractor(nlp), SkillExtractor())


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
def upload_resume(file: UploadFile = File(...), db: Session = Depends(get_db)):
    """Upload a PDF or DOCX resume (max size set by MAX_UPLOAD_MB)."""
    limit = get_settings().max_upload_bytes
    content = file.file.read(limit + 1)  # read one byte over the limit to detect oversize files
    return resume_service.upload_resume(db, file.filename or "", content)


@router.post("/parse", response_model=ParseResponse)
def parse_resume(
    request: ParseRequest,
    db: Session = Depends(get_db),
    parser: ResumeParser = Depends(get_resume_parser),
):
    """Extract structured data from an uploaded resume and save the candidate."""
    resume, parsed = resume_service.parse_resume(db, request.resume_id, parser)
    return ParseResponse(
        resume_id=resume.resume_id, candidate_id=resume.candidate_id,
        parsing_status=resume.parsing_status, data=parsed,
    )
