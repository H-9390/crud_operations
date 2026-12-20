# One-time setup on a new Windows machine:  .\setup.ps1
# Creates .venv, installs dependencies (including the spaCy model) and creates .env.
$ErrorActionPreference = "Stop"

function Find-Python {
    $options = @(@("py", "-3.12"), @("py", "-3.13"), @("py", "-3.11"), @("python"))
    foreach ($option in $options) {
        $exe = $option[0]
        $rest = @($option | Select-Object -Skip 1)
        try {
            $version = & $exe @rest --version 2>$null
            if ($LASTEXITCODE -eq 0) { return @{ Exe = $exe; Args = $rest; Version = $version } }
        } catch { }
    }
    return $null
}

$found = Find-Python
if (-not $found) { throw "Python 3.11+ was not found. Install Python 3.12 from python.org first." }
$exe = $found.Exe
$pyArgs = $found.Args
Write-Host "Using $($found.Version)"

& $exe @pyArgs -m venv .venv
& .\.venv\Scripts\python -m pip install --upgrade pip
& .\.venv\Scripts\python -m pip install -r requirements.txt

if (-not (Test-Path .env)) {
    Copy-Item .env.example .env
    Write-Host "Created .env - edit DATABASE_URL if your PostgreSQL password is not 'postgres'."
}
Write-Host "Done. Next: start PostgreSQL (see RUN_LOCALLY.md), run 'alembic upgrade head', then 'uvicorn app.main:app --reload'."
