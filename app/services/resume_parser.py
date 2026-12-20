"""Orchestrates the NLP extractors to turn resume text into a ParsedResume.

To add a new field:
  1. add the field to schemas/resume.py (ParsedResume)
  2. write a function  def my_field(ctx: ParseContext) -> dict
  3. append it to FIELD_EXTRACTORS below
Nothing else changes.
"""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from app.nlp.entity_extractor import EntityExtractor, split_sections
from app.nlp.skill_extractor import SkillExtractor
from app.schemas.resume import ParsedResume


@dataclass
class ParseContext:
    text: str
    sections: dict[str, list[str]]
    entities: EntityExtractor
    skills: SkillExtractor
    today: date
    results: dict = field(default_factory=dict)  # output of earlier extractors


def _contact(ctx: ParseContext) -> dict:
    header = ctx.sections.get("header", [])
    return {
        "full_name": ctx.entities.extract_name(ctx.text, header),
        "email": ctx.entities.extract_email(ctx.text),
        "phone_number": ctx.entities.extract_phone(ctx.text),
        "location": ctx.entities.extract_location(ctx.text),
    }


def _skills(ctx: ParseContext) -> dict:
    return {"skills": ctx.skills.extract(ctx.text)}


def _education(ctx: ParseContext) -> dict:
    lines = ctx.sections.get("education") or ctx.text.splitlines()
    items = ctx.entities.extract_education([l.strip() for l in lines])
    return {
        "education": items,
        "degrees": [i["degree"] for i in items if i["degree"]],
        "universities": sorted({i["university"] for i in items if i["university"]}),
    }


def _experience(ctx: ParseContext) -> dict:
    # Prefer the experience section; otherwise use everything except education lines.
    lines = ctx.sections.get("experience")
    if not lines:
        education = set(ctx.sections.get("education", []))
        lines = [l.strip() for l in ctx.text.splitlines() if l.strip() and l.strip() not in education]
    entries = ctx.entities.extract_work_experience(lines)
    years = ctx.entities.calculate_years(entries, ctx.today)
    if years is None:
        years = ctx.entities.extract_explicit_years(ctx.text)

    # Current job = open-ended entry, else the one that ended last.
    ordered = sorted(entries, key=lambda e: (e["is_current"], e["end_date"] or ctx.today), reverse=True)
    current = ordered[0] if ordered else None
    previous = ordered[1:] if current else []
    return {
        "work_experience": entries,
        "total_experience_years": years,
        "current_company": current["company_name"] if current else None,
        "current_designation": current["designation"] if current else None,
        "previous_companies": list(dict.fromkeys(e["company_name"] for e in previous if e["company_name"])),
        "previous_roles": list(dict.fromkeys(e["designation"] for e in previous if e["designation"])),
    }


def _certifications(ctx: ParseContext) -> dict:
    return {"certifications": ctx.entities.extract_certifications(
        ctx.text, ctx.sections.get("certifications", []))}


FIELD_EXTRACTORS: list[Callable[[ParseContext], dict]] = [
    _contact, _skills, _education, _experience, _certifications,
]

# How much each field contributes to the confidence score (sums to 1.0).
CONFIDENCE_WEIGHTS = {
    "full_name": 0.15, "email": 0.15, "phone_number": 0.10, "location": 0.05,
    "skills": 0.20, "education": 0.15, "work_experience": 0.15, "current_designation": 0.05,
}


class ResumeParser:
    def __init__(self, entities: EntityExtractor, skills: SkillExtractor):
        self.entities = entities
        self.skills = skills

    def parse(self, text: str, today: date | None = None) -> ParsedResume:
        ctx = ParseContext(
            text=text, sections=split_sections(text), entities=self.entities,
            skills=self.skills, today=today or date.today(),
        )
        for extractor in FIELD_EXTRACTORS:
            ctx.results.update(extractor(ctx))
        results = ctx.results
        confidence = sum(w for name, w in CONFIDENCE_WEIGHTS.items() if results.get(name))
        return ParsedResume(**results, extraction_confidence=round(confidence, 2))
