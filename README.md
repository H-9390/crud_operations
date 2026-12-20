# AI Resume Parsing & Candidate Screening System

FastAPI + spaCy + SQLAlchemy + PostgreSQL. Upload a PDF/DOCX resume, extract structured candidate
data with NLP, and store it in a normalized database.

> Scores and extracted data are an **automated screening aid, not a hiring decision**.

## Status

| Step | Module | State |
|------|--------|-------|
| 1 | Project structure, config, DB connection, logging, error handling | Done |
| 2 | PostgreSQL models + Alembic migration | Done |
| 3 | Resume upload (validation, extraction, secure storage, duplicates) | Done |
| 4 | AI resume parsing (spaCy NER + EntityRuler + regex + keywords) | Done |
| 5 | Candidate list / get / delete | Next |
| 6 | Candidate search, filters, pagination, skill match % | Planned |
| 7 | Job description matching (skills 50 / experience 25 / education 15 / designation 10) | Planned |

## 1. Setup (Windows PowerShell)

Requirements: Python 3.12+ (3.11 also works), PostgreSQL 16.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

### Database

```sql
-- in psql or pgAdmin
CREATE DATABASE resume_db;
```

```powershell
Copy-Item .env.example .env      # then put your postgres password in DATABASE_URL
alembic upgrade head             # creates all tables
```

## 2. Run

```powershell
uvicorn app.main:app --reload
```

- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

## 3. Try it

```powershell
# 1) upload
curl.exe -X POST http://127.0.0.1:8000/api/resumes/upload -F "file=@rahul_sharma.pdf"
# 2) parse (use the resume_id from step 1)
curl.exe -X POST http://127.0.0.1:8000/api/resumes/parse -H "Content-Type: application/json" -d '{\"resume_id\": 1}'
```

Upload response (`201`, contains no personal data):

```json
{ "resume_id": 1, "file_name": "rahul_sharma.pdf", "parsing_status": "uploaded",
  "uploaded_date": "2024-06-01T10:15:00Z",
  "message": "Resume uploaded. Call POST /api/resumes/parse to extract its data." }
```

Parse response (`200`, abridged):

```json
{
  "resume_id": 1, "candidate_id": 1, "parsing_status": "parsed",
  "data": {
    "full_name": "Rahul Sharma", "email": "rahul.sharma@example.com",
    "phone_number": "+919876543210", "location": "Hyderabad, Telangana",
    "skills": [".NET", "Angular", "Azure", "C#", "Docker", "SQL Server", "TypeScript"],
    "education": [{ "degree": "B.Tech in Computer Science", "university": "JNTU Hyderabad", "graduation_year": 2016 }],
    "total_experience_years": 8.0,
    "current_company": "Infosys Ltd", "current_designation": "Senior Software Engineer",
    "previous_companies": ["Tech Mahindra"], "previous_roles": ["Software Engineer"],
    "certifications": ["AWS Certified Solutions Architect"],
    "extraction_confidence": 0.9
  }
}
```

### Error responses

All errors are JSON: `{"detail": "..."}`.

| Status | Cause |
|--------|-------|
| 400 | Empty file, corrupted file, or content does not match extension |
| 409 | Same file already uploaded (matched by SHA-256 hash) |
| 413 | File larger than `MAX_UPLOAD_MB` |
| 415 | Not a `.pdf` / `.docx` |
| 422 | Password-protected, scanned/blank document, or invalid request body |
| 404 | `resume_id` does not exist |
| 500 | Unexpected error (details only in server log) |

## 4. Tests

```powershell
pytest -v
```

Tests use an in-memory SQLite database and a temporary folder, so PostgreSQL is not needed.
Sample PDFs and DOCX files are generated in code from realistic resume text (`app/tests/samples.py`).

## 5. Project layout

| Path | Responsibility |
|------|----------------|
| `app/main.py` | Creates the FastAPI app, registers routers, maps exceptions to JSON |
| `app/config.py` | Settings from environment / `.env` (DB URL, size limit, storage folder) |
| `app/database.py` | SQLAlchemy engine with connection pool, `get_db` dependency |
| `app/models/` | Tables: `candidate.py` (Candidate, Education, WorkExperience), `skill.py` (Skill, CandidateSkill), `resume.py` |
| `app/schemas/resume.py` | Pydantic request/response shapes |
| `app/routers/resumes.py` | HTTP endpoints only; no business logic |
| `app/services/text_extractor.py` | PDF (PyMuPDF) and DOCX (python-docx) to text |
| `app/services/resume_service.py` | Upload and parse workflow |
| `app/services/resume_parser.py` | Runs the field extractors; registry makes new fields easy to add |
| `app/services/candidate_service.py` | Saves parsed data to the database |
| `app/nlp/patterns.py` | Skill aliases, degrees, cities, regexes (edit here to improve accuracy) |
| `app/nlp/entity_extractor.py` | spaCy pipeline + EntityRuler, name/phone/location/education/experience logic |
| `app/nlp/skill_extractor.py` | Keyword skill matching |
| `app/utils/` | File validation, custom errors, logging setup |
| `alembic/` | Database migrations |
| `storage/resumes/` | Uploaded files (git-ignored) |

## 6. What was built and why

**Request flow:** router, then service, then NLP or database. Routers never talk to the database or NLP directly.

**Upload** (`resume_service.upload_resume`)
1. Check extension, size, and the file's first bytes (a renamed `.txt` is rejected).
2. Hash the file with SHA-256. If the hash exists, return 409 (duplicate).
3. Extract text now, so corrupted, blank/scanned, and password-protected files fail early.
4. Save under a random `uuid` name, never the user's filename (prevents path tricks).
5. Insert a `resumes` row with status `uploaded`.

**Parse** (`resume_service.parse_resume`)
1. Re-extract the text from the stored file.
2. `ResumeParser` runs these field extractors: contact, skills, education, experience, certifications.
3. The candidate is saved. If a candidate with the same email exists, it is updated instead of duplicated.
4. The resume is marked `parsed` with an `extraction_confidence` (0 to 1: weighted share of fields found). On failure it is marked `failed`.

**NLP techniques used**
- **spaCy NER** (`en_core_web_sm`): PERSON (name fallback), GPE (location fallback), ORG (company fallback).
- **EntityRuler**: custom labels `DEGREE`, `CERTIFICATION`, `CITY`, placed before NER so custom rules win.
- **Regular expressions**: email, phone, degrees, date ranges, "N years of experience".
- **Keyword matching**: skills with boundaries so `Java` does not match `JavaScript`; `C#`, `.NET`, `Node.js` work.
- **Experience years**: job date ranges are merged so overlapping jobs are not double counted. If no ranges exist, it falls back to "X years of experience" text.

**Database**: tables `candidates`, `skills`, `candidate_skills`, `education`, `work_experience`, `resumes`.
Columns use snake_case (PostgreSQL convention), e.g. `CandidateId` becomes `candidate_id`.
Foreign keys use `ON DELETE CASCADE`. Unique: `candidates.email`, `skills.skill_name`, `resumes.file_hash`.
Indexes on foreign keys and on location, experience, company, parsing status.
Extra column `resumes.file_hash` was added for duplicate detection; `resumes.candidate_id` is nullable until parsing.

**Security and performance**: extension + size + signature validation, random file names, ORM only (no raw SQL),
generic 500 errors with details only in logs, no resume text or personal data written to logs,
connection pool (`DB_POOL_SIZE`, `pool_pre_ping`), spaCy model loaded once and reused.

## 7. Known limitations

- Extraction is rule-based and tuned for common English resume layouts. Unusual layouts lower accuracy; check `extraction_confidence`.
- Scanned (image-only) PDFs are rejected; there is no OCR.
- Skill and city lists are finite. Add entries in `app/nlp/patterns.py`.
- The parse endpoint returns personal data by design. Add authentication before exposing the API.
- `.venv` was first created with Python 3.11 while 3.12 was being installed. Recreate it with 3.12 as shown above.

## 8. Adding a new extracted field

1. Add the field to `ParsedResume` in `app/schemas/resume.py`.
2. Write `def my_field(ctx: ParseContext) -> dict` in `app/services/resume_parser.py`.
3. Append it to `FIELD_EXTRACTORS`.
