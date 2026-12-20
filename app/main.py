"""FastAPI application entry point.  Run:  uvicorn app.main:app --reload"""
import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.routers import candidates, resumes
from app.utils.errors import AppError
from app.utils.logging_config import setup_logging

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description=(
        "Upload resumes, extract candidate data with spaCy NLP, and screen candidates. "
        "Scores are an automated screening aid, not a hiring decision."
    ),
)
app.include_router(resumes.router)
app.include_router(candidates.router)


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.message})


@app.exception_handler(Exception)
async def unhandled_error_handler(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error")  # full traceback goes to the log only
    return JSONResponse(status_code=500, content={"detail": "Internal server error."})


@app.get("/health", tags=["System"])
def health() -> dict:
    return {"status": "ok"}
