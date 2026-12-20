"""Unit tests for the NLP extractors, using realistic resume text."""
from datetime import date

import pytest

from app.tests.samples import PRIYA_RESUME, RAHUL_RESUME

TODAY = date(2024, 6, 1)


@pytest.fixture(scope="module")
def rahul(parser):
    return parser.parse(RAHUL_RESUME, today=TODAY)


@pytest.fixture(scope="module")
def priya(parser):
    return parser.parse(PRIYA_RESUME, today=TODAY)


def test_email(rahul, priya):
    assert rahul.email == "rahul.sharma@example.com"
    assert priya.email == "priya.nair@mail.com"


def test_phone(rahul, priya):
    assert rahul.phone_number == "+919876543210"
    assert priya.phone_number == "+447911123456"


def test_phone_ignores_year_ranges(parser):
    assert parser.entities.extract_phone("Worked 2016 - 2019 and 2020 - 2023") is None


def test_name(rahul, priya):
    assert rahul.full_name == "Rahul Sharma"
    assert priya.full_name == "Priya Nair"


def test_location(rahul, priya):
    assert rahul.location == "Hyderabad, Telangana"
    assert priya.location.startswith("London")


def test_location_does_not_run_onto_next_line(parser):
    text = "Rahul Sharma\nrahul@example.com\nHyderabad, Telangana\nSUMMARY\nEngineer"
    assert parser.entities.extract_location(text) == "Hyderabad, Telangana"


def test_skills(rahul, priya):
    for skill in ["C#", ".NET", "Angular", "SQL Server", "Azure", "Docker", "TypeScript"]:
        assert skill in rahul.skills
    assert "Java" not in rahul.skills and "JavaScript" not in rahul.skills
    assert {"Python", "spaCy", "PyTorch"} <= set(priya.skills)


def test_java_does_not_match_javascript(parser):
    assert parser.skills.extract("I know JavaScript") == ["JavaScript"]


def test_education(rahul, priya):
    assert rahul.education[0].degree.startswith("B.Tech")
    assert "JNTU" in rahul.education[0].university
    assert rahul.education[0].graduation_year == 2016
    assert priya.education[0].degree.startswith("Master of Science")
    assert priya.education[0].university == "University of Edinburgh"
    assert priya.education[0].graduation_year == 2018


def test_experience_years_and_companies(rahul):
    assert rahul.current_company == "Infosys Ltd"
    assert rahul.current_designation == "Senior Software Engineer"
    assert rahul.previous_companies == ["Tech Mahindra"]
    assert rahul.previous_roles == ["Software Engineer"]
    # Jun 2016 -> Jun 2024 is about 8 years
    assert 7.5 <= rahul.total_experience_years <= 8.5


def test_experience_alternative_layouts(priya):
    assert priya.current_company == "Barclays Technologies"
    assert priya.current_designation == "Data Scientist"
    assert "Accenture Solutions" in priya.previous_companies


def test_overlapping_jobs_not_double_counted(parser):
    entries = [
        {"start_date": date(2020, 1, 1), "end_date": date(2022, 1, 1)},
        {"start_date": date(2021, 1, 1), "end_date": date(2023, 1, 1)},
    ]
    assert parser.entities.calculate_years(entries, TODAY) == 3.0


def test_explicit_years_fallback(parser):
    result = parser.parse("Jane Doe\njane@x.com\nSummary\n6+ years of experience in Python.", today=TODAY)
    assert result.total_experience_years == 6.0


def test_certifications(rahul):
    assert "AWS Certified Solutions Architect" in rahul.certifications
    assert any("Azure Developer" in c for c in rahul.certifications)


def test_confidence_between_zero_and_one(rahul):
    assert 0.8 <= rahul.extraction_confidence <= 1.0


def test_garbage_text_does_not_crash(parser):
    result = parser.parse("lorem ipsum dolor sit amet", today=TODAY)
    assert result.email is None and result.skills == []
