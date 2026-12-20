"""Job-description matching. An automated screening aid, NOT a hiring decision.

Weights: technical skills 50%, experience 25%, education 15%, job designation 10%.
If the job description does not state a requirement (for example no years of experience),
that component is skipped and the remaining weights are scaled up to total 100%.
"""
import re

from app.models import Candidate
from app.nlp.skill_extractor import SkillExtractor, get_skill_extractor
from app.schemas.matching import (
    ComponentScore, DesignationComparison, EducationComparison, ExperienceComparison,
    MatchResponse, ScoreBreakdown,
)

WEIGHTS = {"skills": 0.50, "experience": 0.25, "education": 0.15, "designation": 0.10}

LEVEL_NAMES = {1: "Diploma", 2: "Bachelor's", 3: "Master's", 4: "Doctorate"}

# Strict patterns for job descriptions (plain words, to avoid false hits such as "MS Office").
_JD_LEVELS = [
    (4, re.compile(r"\b(?:ph\.?\s?d|doctorate)\b", re.I)),
    (3, re.compile(r"\b(?:master'?s?|m\.?\s?tech|m\.?\s?sc|mca|mba|m\.e)\b", re.I)),
    (2, re.compile(r"\b(?:bachelor'?s?|b\.?\s?tech|b\.?\s?sc|bca|bba|b\.e|graduate|degree)\b", re.I)),
    (1, re.compile(r"\bdiploma\b", re.I)),
]
# Candidate degrees are short strings from the resume, so bare "BE" / "MS" are safe to accept.
_DEGREE_ABBREVIATIONS = [(3, re.compile(r"\b(?:ME|MS|MA)\b")), (2, re.compile(r"\b(?:BE|BS|BA)\b"))]

_YEARS_RE = re.compile(r"(\d{1,2})(?:\s*(?:-|–|to)\s*\d{1,2})?\s*\+?\s*(?:years?|yrs?)", re.I)
_TITLE_LINE_RE = re.compile(r"(?:job\s+title|position|role|designation)\s*[:\-]\s*(.+)", re.I)
_STOPWORDS = {"a", "an", "the", "of", "and", "for", "with", "in", "at", "to", "or", "-", "&"}


def classify_level(text: str | None, strict: bool = False) -> int | None:
    """Return the highest education level mentioned in the text (1-4), or None."""
    if not text:
        return None
    levels = [level for level, pattern in _JD_LEVELS if pattern.search(text)]
    if not strict:
        levels += [level for level, pattern in _DEGREE_ABBREVIATIONS if pattern.search(text)]
    return max(levels) if levels else None


def required_education_level(job_description: str) -> int | None:
    """The lowest level the job description mentions ("Bachelor's or Master's" means Bachelor's)."""
    levels = [level for level, pattern in _JD_LEVELS if pattern.search(job_description)]
    return min(levels) if levels else None


def required_years(job_description: str) -> float | None:
    values = [float(m.group(1)) for m in _YEARS_RE.finditer(job_description)]
    return max(values) if values else None


def job_title(job_description: str) -> str | None:
    labelled = _TITLE_LINE_RE.search(job_description)
    if labelled:
        return labelled.group(1).strip()[:100]
    first = next((l.strip() for l in job_description.splitlines() if l.strip()), "")
    return first if first and len(first.split()) <= 8 else None


def _tokens(title: str | None) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9#+.]+", (title or "").lower()) if t not in _STOPWORDS}


def designation_score(title: str | None, candidate: Candidate) -> tuple[float, str | None]:
    """Share of job-title words found in the candidate's best designation (current role counts fully,
    previous roles count 80%)."""
    wanted = _tokens(title)
    if not wanted:
        return 0.0, None
    options = [(candidate.current_designation, 1.0)] + [
        (e.designation, 0.8) for e in candidate.experience
    ]
    best_score, best_title = 0.0, candidate.current_designation
    for designation, factor in options:
        if not designation:
            continue
        score = len(wanted & _tokens(designation)) / len(wanted) * factor
        if score > best_score:
            best_score, best_title = score, designation
    return best_score, best_title


def _band(percent: float) -> str:
    if percent >= 75:
        return "Strong match"
    if percent >= 50:
        return "Moderate match"
    return "Weak match"


def match_candidate(
    candidate: Candidate, job_description: str, skill_extractor: SkillExtractor | None = None
) -> MatchResponse:
    extractor = skill_extractor or get_skill_extractor()

    # ---- skills (50%) ----
    required_skills = extractor.extract(job_description)
    candidate_skills = {cs.skill.skill_name for cs in candidate.skills}
    candidate_lower = {s.lower() for s in candidate_skills}
    matched = [s for s in required_skills if s.lower() in candidate_lower]
    missing = [s for s in required_skills if s.lower() not in candidate_lower]
    skills_score = len(matched) / len(required_skills) * 100 if required_skills else None

    # ---- experience (25%) ----
    need_years = required_years(job_description)
    have_years = candidate.total_experience
    experience_score = None
    if need_years:
        experience_score = min((have_years or 0) / need_years, 1.0) * 100

    # ---- education (15%) ----
    need_level = required_education_level(job_description)
    candidate_levels = [classify_level(e.degree) for e in candidate.education]
    have_level = max((l for l in candidate_levels if l), default=None)
    education_score = None
    if need_level:
        if have_level is None:
            education_score = 0.0
        elif have_level >= need_level:
            education_score = 100.0
        else:
            education_score = 50.0 if have_level == need_level - 1 else 0.0

    # ---- designation (10%) ----
    title = job_title(job_description)
    designation_value, best_designation = designation_score(title, candidate)
    designation_pct = designation_value * 100 if _tokens(title) else None

    scores = {
        "skills": skills_score, "experience": experience_score,
        "education": education_score, "designation": designation_pct,
    }
    evaluable = {k: w for k, w in WEIGHTS.items() if scores[k] is not None}
    total_weight = sum(evaluable.values())
    overall = (
        sum(scores[k] * w for k, w in evaluable.items()) / total_weight if total_weight else 0.0
    )
    overall = round(overall, 1)

    def component(name: str) -> ComponentScore:
        return ComponentScore(
            score=None if scores[name] is None else round(scores[name], 1),
            weight=WEIGHTS[name],
            applied_weight=round(WEIGHTS[name] / total_weight, 3) if name in evaluable else 0.0,
        )

    suitability = _band(overall)
    parts = []
    if required_skills:
        parts.append(f"matches {len(matched)} of {len(required_skills)} required skills"
                     + (f" (missing: {', '.join(missing)})" if missing else ""))
    else:
        parts.append("no known technical skills were found in the job description")
    if need_years:
        parts.append(f"has {have_years or 0:g} years of experience against {need_years:g} required")
    if need_level:
        parts.append("meets the education requirement" if (have_level or 0) >= need_level
                     else "does not clearly meet the education requirement")
    summary = f"{suitability} ({overall}%): the candidate " + "; ".join(parts) + "."

    return MatchResponse(
        candidate_id=candidate.candidate_id,
        overall_match_percentage=overall,
        suitability=suitability,
        summary=summary,
        matched_skills=matched,
        missing_skills=missing,
        breakdown=ScoreBreakdown(**{name: component(name) for name in WEIGHTS}),
        experience_comparison=ExperienceComparison(
            required_years=need_years, candidate_years=have_years,
            meets_requirement=None if not need_years else (have_years or 0) >= need_years,
        ),
        education_comparison=EducationComparison(
            required_level=LEVEL_NAMES.get(need_level), candidate_level=LEVEL_NAMES.get(have_level),
            meets_requirement=None if not need_level else (have_level or 0) >= need_level,
        ),
        designation_comparison=DesignationComparison(
            job_title=title, candidate_designation=best_designation,
        ),
    )
