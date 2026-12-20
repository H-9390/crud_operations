# How to run this project locally (Windows)

This guide takes you from a fresh clone to testing the API in Swagger UI.

## 1. Install these once

| Software | Version | Notes |
|----------|---------|-------|
| Python | 3.12 (3.11 to 3.13 also work) | Tick **Add python.exe to PATH** in the installer. Do not use 3.14 or newer: spaCy and PyMuPDF have no packages for them yet. |
| Git | any recent | git-scm.com |
| PostgreSQL | 16 | Install it locally **or** use Docker Desktop (section 3). |

Check your versions:

```powershell
py -0p            # lists installed Pythons
git --version
```

## 2. Get the code and install packages

```powershell
git clone https://github.com/H-9390/crud_operations.git
cd crud_operations
git checkout kasi_feature_development
.\setup.ps1
```

`setup.ps1` finds a suitable Python, creates the `.venv` folder, installs every package (including the
spaCy English model) and creates `.env`. It takes a few minutes and needs internet access.

If PowerShell says scripts are disabled, run this once and try again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## 3. Start PostgreSQL and create the database

Choose one option.

**Option A: Docker (no PostgreSQL install, no password to set up)**

```powershell
docker compose up -d
```

This starts PostgreSQL 16 with database `resume_db`, user `postgres`, password `postgres`. These match the
default `DATABASE_URL` in `.env`, so you change nothing.

**Option B: PostgreSQL installed on your PC**

1. Open **SQL Shell (psql)** or pgAdmin and run: `CREATE DATABASE resume_db;`
2. Open `.env` and put your own password in `DATABASE_URL`:

   ```
   DATABASE_URL=postgresql+psycopg://postgres:YOUR_PASSWORD@localhost:5432/resume_db
   ```

   If the password contains special characters, URL-encode them (`@` becomes `%40`, `#` becomes `%23`).

## 4. Start the application

```powershell
.\run_local.ps1
```

This creates the tables (`alembic upgrade head`) and starts the server. The same thing by hand:

```powershell
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\uvicorn app.main:app --reload
```

Leave this window open. Stop the server with `Ctrl+C`.

Open these in your browser:

| URL | What it is |
|-----|------------|
| http://127.0.0.1:8000/docs | Swagger UI, where you test the API |
| http://127.0.0.1:8000/redoc | Read-only API documentation |
| http://127.0.0.1:8000/health | Returns `{"status":"ok"}` |

## 5. Test in Swagger UI

In each endpoint, click **Try it out**, fill in the values, then click **Execute**. Do them in this order.

| Step | Endpoint | What to enter | Expected result |
|------|----------|---------------|-----------------|
| 1 | `POST /api/resumes/upload` | Choose a `.pdf` or `.docx` resume | `201` and a `resume_id` |
| 2 | `POST /api/resumes/parse` | `{"resume_id": 1}` | `200` with name, email, phone, skills, education, experience |
| 3 | `GET /api/candidates` | Leave blank, or set `page_size` and `sort_by` | List of candidates without email or phone |
| 4 | `GET /api/candidates/search` | `skills`: `C#`, `.NET`, `Angular`; `min_experience`: `5`; `location`: `Hyderabad` | Matching candidates with `skill_match_percentage` |
| 5 | `GET /api/candidates/{candidate_id}` | The `candidate_id` from step 2 | Full profile with contact details |
| 6 | `POST /api/candidates/match` | See below | Match percentage, matched and missing skills |
| 7 | `DELETE /api/candidates/{candidate_id}` | The `candidate_id` | `204`. The candidate and the stored file are deleted |

Body for step 6:

```json
{
  "candidate_id": 1,
  "job_description": "Senior .NET Developer\nNeed 5+ years of experience with C#, .NET, Angular and Docker. Bachelor's degree required."
}
```

**No resume file?** Copy the sample text from `RAHUL_RESUME` in `app/tests/samples.py` into a Word document,
save it as `.docx`, and upload that.

Things to try on purpose: upload the same file twice (`409`), upload a `.txt` file (`415`), upload a
password-protected PDF (`422`), search with `page_size=1000` (`422`).

## 6. Run the automated tests

```powershell
.\.venv\Scripts\pytest -v
```

The tests use an in-memory database, so PostgreSQL does not need to be running.

## 7. Troubleshooting

| Problem | Cause and fix |
|---------|---------------|
| `Migration failed` or `connection refused` | PostgreSQL is not running. Start it (`docker compose up -d`, or the PostgreSQL service in Windows Services). |
| `password authentication failed` | The password in `.env` is wrong. Fix `DATABASE_URL`. |
| `database "resume_db" does not exist` | Run `CREATE DATABASE resume_db;` (section 3, option B). |
| `No module named 'app'` when running alembic | Run commands from the project root folder (the one containing `app` and `alembic`). |
| `ModuleNotFoundError` for fastapi, spacy and similar | The virtual environment was not used. Use `.\.venv\Scripts\python` and `.\.venv\Scripts\uvicorn`, or run `.\.venv\Scripts\Activate.ps1`. |
| `setup.ps1` fails while installing spaCy or PyMuPDF | Your Python is too new. Install Python 3.12 and run `Remove-Item .venv -Recurse -Force` then `.\setup.ps1`. |
| `Can't find model 'en_core_web_sm'` | Run `.\.venv\Scripts\python -m pip install -r requirements.txt` again. |
| `Address already in use` (port 8000) | Another program uses the port. Run with `--port 8001` and open that port instead. |
| Parse returns many empty fields | The resume layout is unusual or the file is a scanned image. Check `extraction_confidence`. |
| `422` on upload for a PDF | The PDF is password-protected, blank, or a scanned image. |

## 8. Settings (`.env`)

| Setting | Default | Meaning |
|---------|---------|---------|
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/resume_db` | Database connection |
| `MAX_UPLOAD_MB` | `5` | Largest accepted resume |
| `STORAGE_DIR` | `storage/resumes` | Where uploaded files are kept (not committed to git) |
| `LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |

`.env` stays on your machine and is never pushed to git.
