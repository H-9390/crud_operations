"""Shared pytest fixtures: in-memory database, temp file storage and API client."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.database import Base, get_db
from app.main import app
from app.nlp.entity_extractor import EntityExtractor, build_nlp
from app.nlp.skill_extractor import SkillExtractor
from app.services.resume_parser import ResumeParser


@pytest.fixture(scope="session")
def parser() -> ResumeParser:
    """spaCy is slow to load, so build the parser once for the whole test run."""
    return ResumeParser(EntityExtractor(build_nlp(get_settings().spacy_model)), SkillExtractor())


@pytest.fixture()
def db_session():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)()
    yield session
    session.close()
    engine.dispose()


@pytest.fixture()
def client(db_session, tmp_path, monkeypatch, parser):
    from app.routers.resumes import get_resume_parser

    monkeypatch.setattr(get_settings(), "storage_dir", tmp_path)
    app.dependency_overrides[get_db] = lambda: db_session
    app.dependency_overrides[get_resume_parser] = lambda: parser
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()
