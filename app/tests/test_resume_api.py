"""Integration tests: HTTP -> service -> database."""
from sqlalchemy import func, select

from app.models import Candidate, CandidateSkill, Education, Resume, WorkExperience
from app.tests.samples import (
    RAHUL_RESUME, make_blank_pdf, make_docx, make_encrypted_pdf, make_pdf,
)

PDF = "application/pdf"
DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def upload(client, name, data, mime=PDF):
    return client.post("/api/resumes/upload", files={"file": (name, data, mime)})


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_upload_pdf_and_docx(client):
    r1 = upload(client, "rahul.pdf", make_pdf(RAHUL_RESUME))
    r2 = upload(client, "rahul.docx", make_docx(RAHUL_RESUME), DOCX)
    assert r1.status_code == 201 and r2.status_code == 201
    assert r1.json()["parsing_status"] == "uploaded"
    assert "email" not in r1.json()  # no personal data in upload response


def test_file_is_stored_under_random_name(client, tmp_path):
    upload(client, "../../evil name.pdf", make_pdf(RAHUL_RESUME))
    stored = [p.name for p in tmp_path.iterdir()]
    assert len(stored) == 1 and "evil" not in stored[0] and stored[0].endswith(".pdf")


def test_duplicate_upload_rejected(client):
    data = make_pdf(RAHUL_RESUME)
    assert upload(client, "a.pdf", data).status_code == 201
    response = upload(client, "b.pdf", data)
    assert response.status_code == 409


def test_rejects_bad_files(client):
    assert upload(client, "notes.txt", b"hello", "text/plain").status_code == 415
    assert upload(client, "empty.pdf", b"").status_code == 400
    assert upload(client, "fake.pdf", b"just text").status_code == 400
    assert upload(client, "corrupt.pdf", b"%PDF-1.4 garbage").status_code == 400
    assert upload(client, "blank.pdf", make_blank_pdf()).status_code == 422
    assert upload(client, "locked.pdf", make_encrypted_pdf()).status_code == 422


def test_rejects_oversized_file(client, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "max_upload_mb", 0)
    assert upload(client, "big.pdf", make_pdf(RAHUL_RESUME)).status_code == 413


def test_parse_saves_candidate_to_database(client, db_session):
    resume_id = upload(client, "rahul.pdf", make_pdf(RAHUL_RESUME)).json()["resume_id"]
    response = client.post("/api/resumes/parse", json={"resume_id": resume_id})
    assert response.status_code == 200
    body = response.json()
    assert body["parsing_status"] == "parsed"
    assert body["data"]["full_name"] == "Rahul Sharma"
    assert "C#" in body["data"]["skills"]

    candidate = db_session.get(Candidate, body["candidate_id"])
    assert candidate.email == "rahul.sharma@example.com"
    assert candidate.current_company == "Infosys Ltd"
    assert db_session.scalar(select(func.count()).select_from(WorkExperience)) == 2
    assert db_session.scalar(select(func.count()).select_from(Education)) == 1
    assert db_session.scalar(select(func.count()).select_from(CandidateSkill)) >= 8
    resume = db_session.get(Resume, resume_id)
    assert resume.parsing_status == "parsed" and resume.extraction_confidence > 0.8


def test_several_candidates_without_email_can_be_saved(db_session):
    """Candidates without an email must not collide with each other on the unique email column."""
    db_session.add_all([Candidate(full_name="A"), Candidate(full_name="B"), Candidate(full_name="C")])
    db_session.commit()
    assert db_session.scalar(select(func.count()).select_from(Candidate)) == 3


def test_duplicate_email_is_rejected(db_session):
    import pytest
    from sqlalchemy.exc import IntegrityError
    db_session.add_all([Candidate(email="x@y.com"), Candidate(email="x@y.com")])
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_same_person_second_resume_updates_candidate(client, db_session):
    first = upload(client, "a.pdf", make_pdf(RAHUL_RESUME)).json()["resume_id"]
    second = upload(client, "b.docx", make_docx(RAHUL_RESUME), DOCX).json()["resume_id"]
    c1 = client.post("/api/resumes/parse", json={"resume_id": first}).json()["candidate_id"]
    c2 = client.post("/api/resumes/parse", json={"resume_id": second}).json()["candidate_id"]
    assert c1 == c2
    assert db_session.scalar(select(func.count()).select_from(Candidate)) == 1
    assert db_session.scalar(select(func.count()).select_from(WorkExperience)) == 2


def test_parse_validation_and_not_found(client):
    assert client.post("/api/resumes/parse", json={"resume_id": 999}).status_code == 404
    assert client.post("/api/resumes/parse", json={"resume_id": "abc"}).status_code == 422
    assert client.post("/api/resumes/parse", json={"resume_id": -1}).status_code == 422
