"""Tests for job-description matching (unit tests on the service + API tests)."""
from datetime import date

import pytest

from app.models import Candidate, CandidateSkill, Education, Skill, WorkExperience
from app.services import matching_service as m

JD = """Senior .NET Developer
We need 5+ years of experience with C#, .NET and Angular, plus Docker and Kubernetes.
Bachelor's degree in Computer Science required."""


def make_candidate(skills, years, degree, designation="Senior Software Engineer"):
    c = Candidate(candidate_id=1, full_name="Test", total_experience=years, current_designation=designation)
    c.skills = [CandidateSkill(skill=Skill(skill_name=s)) for s in skills]
    c.education = [Education(degree=degree)]
    c.experience = [WorkExperience(designation=designation, start_date=date(2018, 1, 1))]
    return c


def test_jd_parsing_helpers():
    assert m.required_years("5+ years of experience") == 5
    assert m.required_years("3-5 years") == 3  # a range means the lower bound is the minimum
    assert m.required_years("no number here") is None
    assert m.required_education_level("Bachelor's or Master's degree") == 2
    assert m.required_education_level("PhD preferred") == 4
    assert m.required_education_level("Experience with MS Office") is None
    assert m.job_title(JD) == "Senior .NET Developer"
    assert m.job_title("Job Title: Data Engineer\nlots of text") == "Data Engineer"


def test_education_levels():
    assert m.classify_level("B.Tech in Computer Science") == 2
    assert m.classify_level("BE") == 2
    assert m.classify_level("Master of Science in Data Science") == 3
    assert m.classify_level("M.Tech") == 3
    assert m.classify_level("PhD") == 4


def test_strong_match():
    result = m.match_candidate(make_candidate(["C#", ".NET", "Angular", "Docker", "Kubernetes"], 7, "B.Tech"), JD)
    assert result.overall_match_percentage >= 90
    assert result.suitability == "Strong match"
    assert result.missing_skills == []
    assert result.experience_comparison.meets_requirement is True


def test_partial_match_reports_missing_skills_and_scores():
    result = m.match_candidate(make_candidate(["C#", ".NET"], 3, "B.Tech"), JD)
    assert set(result.matched_skills) == {".NET", "C#"}
    assert set(result.missing_skills) == {"Angular", "Docker", "Kubernetes"}
    assert result.breakdown.skills.score == 40.0
    assert result.breakdown.experience.score == 60.0
    assert result.breakdown.education.score == 100.0
    assert result.experience_comparison.meets_requirement is False
    # Job title "Senior .NET Developer" vs "Senior Software Engineer": 1 of 3 words match = 33.3
    assert result.breakdown.designation.score == 33.3
    # 0.5*40 + 0.25*60 + 0.15*100 + 0.10*33.3 = 53.3
    assert result.overall_match_percentage == 53.3
    assert result.suitability == "Moderate match"


def test_weak_match_and_education_gap():
    result = m.match_candidate(make_candidate(["Java"], 1, "Diploma", designation="Intern"), JD)
    assert result.overall_match_percentage < 30
    assert result.suitability == "Weak match"
    assert result.education_comparison.meets_requirement is False


def test_unstated_requirements_are_skipped_and_weights_rescaled():
    result = m.match_candidate(make_candidate(["Python"], 2, "B.Tech", designation="Dev"),
                               "We are hiring a backend engineer who knows Python and Django for our team.")
    assert result.breakdown.experience.score is None
    assert result.breakdown.experience.applied_weight == 0.0
    # Only skills are stated (the first line is a sentence, not a job title), so skills gets 100%.
    assert result.breakdown.designation.score is None
    assert result.breakdown.skills.applied_weight == pytest.approx(1.0)
    assert result.missing_skills == ["Django"]


def test_response_contains_disclaimer():
    result = m.match_candidate(make_candidate(["C#"], 5, "B.Tech"), JD)
    assert "not a hiring decision" in result.disclaimer


def test_match_api_validation(client):
    assert client.post("/api/candidates/match", json={"candidate_id": 1, "job_description": "short"}).status_code == 422
    assert client.post("/api/candidates/match", json={"candidate_id": 999, "job_description": JD}).status_code == 404
