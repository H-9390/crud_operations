# AI Resume Parsing & Candidate Screening System

FastAPI + spaCy + SQLAlchemy + SQL Server. Upload a PDF/DOCX resume, extract structured candidate
data with NLP, search candidates, and score them against a job description.

> Scores and extracted data are an **automated screening aid, not a hiring decision**.

## Status: all modules complete

| Module | Endpoint(s) |
|--------|-------------|
| Resume upload | `POST /api/resumes/upload` |
| AI resume parsing | `POST /api/resumes/parse` |
| SQL Server schema + Alembic | `alembic upgrade head` |
| Candidate list / search / profile / delete | `GET /api/candidates`, `GET /api/candidates/search`, `GET /api/candidates/{id}`, `DELETE /api/candidates/{id}` |
| Job matching | `POST /api/candidates/match` |

## 1. Setup on a new machine (Windows PowerShell)

Needs: Python 3.11 to 3.13 (3.12 recommended; spaCy has no wheels for newer versions yet), Git, SQL Server (Express/Developer/LocalDB instance) and the **ODBC Driver 18 (or 17) for SQL Server**.

```powershell
git clone https://github.com/H-9390/crud_operations.git
cd crud_operations
git checkout kasi_feature_development      # or main, after the pull request is merged
.\setup.ps1                                # creates .venv, installs everything, creates .env
```

`setup.ps1` does the same as:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt   # includes the spaCy model
Copy-Item .env.example .env
```

If PowerShell blocks scripts: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### Database (SQL Server)

1. Create an empty database, for example in SSMS or with
   `sqlcmd -S localhost\YOUR_INSTANCE -E -Q "CREATE DATABASE resume_db"`.
2. Edit `DATABASE_URL` in `.env` (created by `setup.ps1`). `.env.example` has three ready-made options:
   Windows login on the default instance, a named instance such as `localhost\SQLEXPRESS`, or a SQL login.
   To find your instance name, run `Get-Service MSSQL*`: `MSSQL$NAME` means instance `NAME`, and
   `MSSQLSERVER` is the default instance (use plain `localhost`).
3. Create the tables:

```powershell
.\.venv\Scripts\alembic upgrade head
```

## 2. Run

```powershell
.\.venv\Scripts\uvicorn app.main:app --reload
```

Open Swagger UI: **http://127.0.0.1:8000/docs** (ReDoc: `/redoc`, health: `/health`).

## 3. Test everything in Swagger UI (`/docs`)

Do these in order. In each endpoint: click **Try it out**, fill in the values, click **Execute**.

1. **`POST /api/resumes/upload`**: choose a `.pdf` or `.docx` resume file. Expect `201` and a `resume_id`.
   Uploading the same file again returns `409`; a `.txt` file returns `415`.
2. **`POST /api/resumes/parse`**: body `{"resume_id": 1}`. Expect `200` with `candidate_id` and the
   extracted `data` (name, email, phone, skills, education, experience, certifications, confidence).
3. **`GET /api/candidates`**: lists candidates (no email/phone in this list). Try `page_size` and `sort_by`.
4. **`GET /api/candidates/search`**: example "5+ years, C# and .NET and Angular, Hyderabad":
   `min_experience=5`, `location=Hyderabad`, and `skills` = `C#`, `.NET`, `Angular`.
   Swagger encodes `#` for you. Each result has `skill_match_percentage`.
   Switch `skill_match` to `any` to see partial matches ranked by percentage.
5. **`GET /api/candidates/{candidate_id}`**: full profile including email and phone.
6. **`POST /api/candidates/match`**: body:
   ```json
   {
     "candidate_id": 1,
     "job_description": "Senior .NET Developer\nNeed 5+ years of experience with C#, .NET and Angular, plus Docker. Bachelor's degree required."
   }
   ```
   Returns the overall percentage, matched and missing skills, experience comparison and a summary.
7. **`DELETE /api/candidates/{candidate_id}`**: expect `204`; the candidate, related rows and the stored file are removed.

No resume handy? Run `pytest` once; or save the sample text in `app/tests/samples.py` (`RAHUL_RESUME`)
into a Word document and upload that.

## 4. API reference

### Search parameters (`GET /api/candidates/search`)

| Parameter | Meaning |
|-----------|---------|
| `skills` | Repeat or comma-separate. Aliases work: `dotnet`, `c sharp`, `k8s` |
| `skill_match` | `all` (default, needs every skill) or `any` |
| `min_skill_match` | Minimum skill match percentage (0-100) |
| `min_experience`, `max_experience` | Years |
| `education` | Text found in degree or university |
| `company`, `designation` | Current company / designation (partial, case-insensitive) |
| `location` | Partial, case-insensitive |
| `q` | Several keywords separated by spaces or commas; every keyword must match name, title, company, location or a skill |
| `sort_by` | `experience`, `name`, `skill_match`, `candidate_id`. Default is `skill_match` when skills are given |
| `order` | `asc` or `desc` |
| `page`, `page_size` | Pagination. `page_size` max 100 |

Response: `{"items": [...], "total": 4, "page": 1, "page_size": 20, "pages": 1}`.

### Matching score (`POST /api/candidates/match`)

| Component | Weight | How it is scored |
|-----------|--------|------------------|
| Technical skills | 50% | Required skills found in the job description that the candidate has |
| Experience | 25% | Candidate years / required years, capped at 100% |
| Education | 15% | 100% if the candidate's degree level meets the requirement, 50% if one level below |
| Job designation | 10% | Share of job-title words found in the candidate's current (or previous) title |

If the job description does not state a requirement (for example no years), that component is skipped
and the other weights are scaled up so the total is still 100%. The response lists each component's
`applied_weight`. Bands: 75+ Strong, 50-74 Moderate, below 50 Weak.

### Errors

All errors are JSON: `{"detail": "..."}`.

| Status | Cause |
|--------|-------|
| 400 | Empty or corrupted file, or content does not match the extension |
| 404 | Resume or candidate not found |
| 409 | Same file already uploaded (SHA-256 hash) |
| 413 | File larger than `MAX_UPLOAD_MB` |
| 415 | Not a `.pdf` or `.docx` |
| 422 | Password-protected or scanned/blank document, or invalid request values |
| 500 | Unexpected error (details only in the server log) |

## 5. Tests

```powershell
.\.venv\Scripts\pytest -v
```

58 tests. They use an in-memory SQLite database and a temp folder, so SQL Server is not needed. A few tests compile the SQL for the SQL Server dialect to check it is valid there.
Sample PDFs and DOCX files are generated from realistic resume text in `app/tests/samples.py`.

## 6. Project layout

| Path | Responsibility |
|------|----------------|
| `app/main.py` | Creates the app, registers routers, maps exceptions to JSON |
| `app/config.py` | Settings from environment / `.env` |
| `app/database.py` | SQLAlchemy engine with connection pool, `get_db` dependency |
| `app/models/` | Tables: Candidate, Education, WorkExperience, Skill, CandidateSkill, Resume |
| `app/schemas/` | Pydantic request/response models (`resume.py`, `candidate.py`, `matching.py`) |
| `app/routers/resumes.py`, `candidates.py` | HTTP endpoints only, no business logic |
| `app/services/text_extractor.py` | PDF (PyMuPDF) and DOCX (python-docx) to text |
| `app/services/resume_service.py` | Upload and parse workflow |
| `app/services/resume_parser.py` | Runs the field extractors; add new fields by adding one function |
| `app/services/candidate_service.py` | Save, search (dynamic SQLAlchemy filters), profile, delete |
| `app/services/matching_service.py` | Job description scoring |
| `app/nlp/patterns.py` | Skill aliases, degrees, cities, regexes. Edit here to improve accuracy |
| `app/nlp/entity_extractor.py` | spaCy pipeline + EntityRuler, name/phone/location/education/experience logic |
| `app/nlp/skill_extractor.py` | Keyword skill matching and skill alias normalisation |
| `app/utils/` | File validation, custom errors, logging setup |
| `alembic/` | Database migrations |
| `storage/resumes/` | Uploaded files (git-ignored) |
| `setup.ps1`, `.env.example` | Setup helpers |

## 7. How it works

**Request flow:** router, then service, then NLP or database. Routers never talk to the database or NLP directly.

**Upload:** check extension, size and file signature; hash the file and reject duplicates; extract text
(rejects corrupted, blank, scanned and password-protected files); save under a random name; insert a
`resumes` row with status `uploaded`.

**Parse:** re-extract text, run the field extractors, save the candidate (a candidate with the same
email is updated, not duplicated), mark the resume `parsed` with an `extraction_confidence` from 0 to 1.

**NLP techniques:** spaCy NER (PERSON, GPE, ORG fallbacks), EntityRuler with custom labels
(`DEGREE`, `CERTIFICATION`, `CITY`), regular expressions (email, phone, degrees, date ranges),
keyword matching for skills (`Java` does not match `JavaScript`; `C#`, `.NET`, `Node.js` work).
Experience years come from job date ranges with overlaps merged; if none exist, from "N years of experience" text.

**Database:** tables `candidates`, `skills`, `candidate_skills`, `education`, `work_experience`, `resumes`.
Columns are snake_case (`CandidateId` becomes `candidate_id`). Foreign keys cascade on delete.
Unique: `candidates.email`, `skills.skill_name`, `resumes.file_hash`. Indexed: foreign keys, location,
experience, company, parsing status. `resumes.file_hash` was added for duplicate detection.

**Security and performance:** extension + size + signature validation, random stored file names, ORM only
with bound parameters (LIKE wildcards in user input are escaped), generic 500 errors, no resume text
or personal data in logs, connection pooling, spaCy loaded once, pagination capped at 100.
List and search results omit email and phone; only the profile endpoint returns them.

## 8. Limitations

- Extraction is rule-based and tuned for common English resume layouts. Check `extraction_confidence`.
- Scanned (image-only) PDFs are rejected; there is no OCR.
- Skill and city lists are finite. Add entries in `app/nlp/patterns.py`.
- The API has no authentication. Add it before exposing it, because profile and parse return personal data.
- Matching is keyword and rule based; it does not understand synonyms beyond the alias list.

## 9. Adding a new extracted field

1. Add the field to `ParsedResume` in `app/schemas/resume.py`.
2. Write `def my_field(ctx: ParseContext) -> dict` in `app/services/resume_parser.py`.
3. Append it to `FIELD_EXTRACTORS`.
