# Start the API on your machine:  .\run_local.ps1
# Applies database migrations, then starts the server with auto-reload.
# Run .\setup.ps1 once before this, and make sure PostgreSQL is running (see RUN_LOCALLY.md).
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot

if (-not (Test-Path .\.venv\Scripts\python.exe)) {
    throw "Virtual environment not found. Run .\setup.ps1 first."
}
if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Write-Host "Created .env from .env.example"
}

Write-Host "Applying database migrations..."
& .\.venv\Scripts\python -m alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    throw "Migration failed. Is PostgreSQL running, does database 'resume_db' exist, and is DATABASE_URL in .env correct?"
}

Write-Host ""
Write-Host "Swagger UI: http://127.0.0.1:8000/docs   (press Ctrl+C to stop)"
& .\.venv\Scripts\python -m uvicorn app.main:app --reload
