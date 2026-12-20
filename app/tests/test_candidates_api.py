"""Integration tests for candidate list, search, profile and delete."""
from datetime import date

import pytest
from sqlalchemy import func, select

from app.models import Candidate, CandidateSkill, Education, Resume, Skill, WorkExperience
from app.tests.samples import RAHUL_RESUME, make_pdf


def add_candidate(db, name, years, skills, location="Hyderabad", company="Infosys", designation="Software Engineer",
                  degree="B.Tech in Computer Science", university="JNTU Hyderabad", email=None):
    candidate = Candidate(
        full_name=name, email=email or f"{name.split()[0].lower()}@example.com", phone_number="+919999999999",
        location=location, total_experience=years, current_company=company, current_designation=designation,
    )
    db.add(candidate)
    db.flush()
    candidate.education = [Education(degree=degree, university=university, graduation_year=2015)]
    candidate.experience = [WorkExperience(
        company_name=company, designation=designation, start_date=date(2018, 1, 1))]
    for skill_name in skills:
        skill = db.scalar(select(Skill).where(Skill.skill_name == skill_name)) or Skill(skill_name=skill_name)
        db.add(skill)
        db.flush()
        db.add(CandidateSkill(candidate_id=candidate.candidate_id, skill_id=skill.skill_id))
    db.commit()
    return candidate


@pytest.fixture()
def seeded(db_session):
    db = db_session
    return {
        "asha": add_candidate(db, "Asha Rao", 7, ["C#", ".NET", "Angular", "SQL Server"], designation="Senior Software Engineer"),
        "vikram": add_candidate(db, "Vikram Singh", 6, ["C#", ".NET"], location="Pune", company="TCS"),
        "neha": add_candidate(db, "Neha Gupta", 3, ["Python", "FastAPI", "Angular"], company="Wipro",
                              designation="Python Developer", degree="M.Tech in AI", university="IIT Hyderabad"),
        "john": add_candidate(db, "John Miller", 10, ["Java", "Spring Boot"], location="London", company="Barclays",
                              designation="Tech Lead", degree="Master of Science", university="University of Edinburgh"),
    }


def names(response):
    return [item["full_name"] for item in response.json()["items"]]


def test_list_with_pagination(client, seeded):
    body = client.get("/api/candidates", params={"page_size": 3}).json()
    assert body["total"] == 4 and body["pages"] == 2 and len(body["items"]) == 3
    page2 = client.get("/api/candidates", params={"page_size": 3, "page": 2}).json()
    assert len(page2["items"]) == 1


def test_list_hides_contact_details(client, seeded):
    item = client.get("/api/candidates").json()["items"][0]
    assert "email" not in item and "phone_number" not in item


def test_the_example_search(client, seeded):
    """5+ years, C# and .NET, Angular, Hyderabad."""
    r = client.get("/api/candidates/search", params={
        "min_experience": 5, "skills": ["C#", ".NET", "Angular"], "location": "Hyderabad"})
    assert r.status_code == 200
    assert names(r) == ["Asha Rao"]
    assert r.json()["items"][0]["skill_match_percentage"] == 100.0


def test_skill_aliases_and_comma_input(client, seeded):
    r = client.get("/api/candidates/search", params={"skills": "dotnet,c sharp"})
    assert sorted(names(r)) == ["Asha Rao", "Vikram Singh"]


def test_any_skill_mode_with_match_percentage_sorting(client, seeded):
    r = client.get("/api/candidates/search", params={
        "skills": ["C#", ".NET", "Angular"], "skill_match": "any"})
    items = r.json()["items"]
    assert [i["full_name"] for i in items] == ["Asha Rao", "Vikram Singh", "Neha Gupta"]
    assert [i["skill_match_percentage"] for i in items] == [100.0, 66.7, 33.3]


def test_min_skill_match_filter(client, seeded):
    r = client.get("/api/candidates/search", params={
        "skills": ["C#", ".NET", "Angular"], "skill_match": "any", "min_skill_match": 60})
    assert names(r) == ["Asha Rao", "Vikram Singh"]


def test_other_filters(client, seeded):
    search = lambda **p: names(client.get("/api/candidates/search", params=p))
    assert search(company="wipro") == ["Neha Gupta"]
    assert search(designation="lead") == ["John Miller"]
    assert search(education="IIT") == ["Neha Gupta"]
    assert search(education="edinburgh") == ["John Miller"]
    assert search(location="london") == ["John Miller"]
    assert sorted(search(max_experience=6)) == ["Neha Gupta", "Vikram Singh"]


def test_multiple_keywords_must_all_match(client, seeded):
    search = lambda q: names(client.get("/api/candidates/search", params={"q": q}))
    assert sorted(search("angular hyderabad")) == ["Asha Rao", "Neha Gupta"]
    assert search("angular senior") == ["Asha Rao"]
    assert search("angular london") == []


def test_sorting(client, seeded):
    by = lambda **p: names(client.get("/api/candidates/search", params=p))
    assert by(sort_by="experience", order="desc") == ["John Miller", "Asha Rao", "Vikram Singh", "Neha Gupta"]
    assert by(sort_by="experience", order="asc")[0] == "Neha Gupta"
    assert by(sort_by="name", order="asc") == ["Asha Rao", "John Miller", "Neha Gupta", "Vikram Singh"]


def test_sql_injection_and_wildcards_are_treated_as_text(client, seeded):
    assert client.get("/api/candidates/search", params={"location": "'; DROP TABLE candidates; --"}).json()["total"] == 0
    assert client.get("/api/candidates/search", params={"company": "%"}).json()["total"] == 0
    assert client.get("/api/candidates").json()["total"] == 4


def test_search_input_validation(client, seeded):
    assert client.get("/api/candidates/search", params={"page": 0}).status_code == 422
    assert client.get("/api/candidates/search", params={"page_size": 1000}).status_code == 422
    assert client.get("/api/candidates/search", params={"sort_by": "salary"}).status_code == 422
    assert client.get("/api/candidates/search", params={"min_experience": -1}).status_code == 422


def test_profile(client, seeded):
    cid = seeded["asha"].candidate_id
    body = client.get(f"/api/candidates/{cid}").json()
    assert body["email"] == "asha@example.com"
    assert body["skills"] == [".NET", "Angular", "C#", "SQL Server"]
    assert body["education"][0]["university"] == "JNTU Hyderabad"
    assert body["experience"][0]["company_name"] == "Infosys"
    assert client.get("/api/candidates/9999").status_code == 404


def test_delete_removes_rows_and_files(client, db_session, tmp_path):
    rid = client.post("/api/resumes/upload", files={"file": ("r.pdf", make_pdf(RAHUL_RESUME), "application/pdf")}).json()["resume_id"]
    cid = client.post("/api/resumes/parse", json={"resume_id": rid}).json()["candidate_id"]
    assert len(list(tmp_path.iterdir())) == 1

    assert client.delete(f"/api/candidates/{cid}").status_code == 204
    assert client.get(f"/api/candidates/{cid}").status_code == 404
    assert list(tmp_path.iterdir()) == []
    for model in (Candidate, Education, WorkExperience, CandidateSkill, Resume):
        assert db_session.scalar(select(func.count()).select_from(model)) == 0
    assert client.delete(f"/api/candidates/{cid}").status_code == 404


def test_end_to_end_upload_parse_search_match(client):
    rid = client.post("/api/resumes/upload", files={"file": ("r.pdf", make_pdf(RAHUL_RESUME), "application/pdf")}).json()["resume_id"]
    cid = client.post("/api/resumes/parse", json={"resume_id": rid}).json()["candidate_id"]
    found = client.get("/api/candidates/search", params={"skills": ["C#", ".NET", "Angular"], "min_experience": 5, "location": "Hyderabad"})
    assert [i["candidate_id"] for i in found.json()["items"]] == [cid]
    match = client.post("/api/candidates/match", json={
        "candidate_id": cid, "job_description": "Senior Software Engineer\nNeed 5+ years of C#, .NET and Angular. Bachelor's degree."})
    assert match.status_code == 200 and match.json()["overall_match_percentage"] >= 90
