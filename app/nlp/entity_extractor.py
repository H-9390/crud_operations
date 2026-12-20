"""Entity extraction: spaCy NER + EntityRuler + regular expressions + keyword rules."""
import logging
import re
from datetime import date

import spacy
from spacy.language import Language

from app.nlp import patterns as P

logger = logging.getLogger(__name__)

BULLET_CHARS = "•●▪■◦-–—*·➢➤✓ \t"
NAME_BLOCKLIST = {
    "resume", "curriculum", "vitae", "cv", "profile", "summary", "objective", "contact",
    "email", "phone", "address", "education", "experience", "skills", "projects",
}
_SPLIT_SEGMENTS_RE = re.compile(r"\s*(?:,|\||@|\sat\s|\s[-–—]\s|\(|\))\s*", re.IGNORECASE)


def build_nlp(model_name: str) -> Language:
    """Load the spaCy model and add our custom EntityRuler on top of the statistical NER.

    If the model is not installed we fall back to a blank English pipeline so the
    rule-based extraction still works (name/location NER fallbacks are then skipped).
    """
    try:
        nlp = spacy.load(model_name, disable=["lemmatizer"])
        ruler = nlp.add_pipe(
            "entity_ruler", before="ner",
            config={"phrase_matcher_attr": "LOWER", "overwrite_ents": True},
        )
    except OSError:
        logger.warning("spaCy model '%s' not found; using blank pipeline", model_name)
        nlp = spacy.blank("en")
        ruler = nlp.add_pipe("entity_ruler", config={"phrase_matcher_attr": "LOWER"})
    ruler.add_patterns(
        [{"label": "DEGREE", "pattern": p} for p in P.DEGREE_PHRASES]
        + [{"label": "CERTIFICATION", "pattern": p} for p in P.CERTIFICATION_PHRASES]
        + [{"label": "CITY", "pattern": c} for c in P.KNOWN_CITIES]
    )
    return nlp


def split_sections(text: str) -> dict[str, list[str]]:
    """Group resume lines under their section headings (experience, education, ...)."""
    sections: dict[str, list[str]] = {"header": []}
    current = "header"
    for raw in text.splitlines():
        line = raw.strip()
        key = P.SECTION_HEADINGS.get(line.lower().rstrip(":").strip())
        if key and len(line) < 40:
            current = key
            sections.setdefault(current, [])
        elif line:
            sections[current].append(line)
    return sections


def _clean(line: str) -> str:
    return line.strip(BULLET_CHARS).strip()


class EntityExtractor:
    """Holds the spaCy pipeline and exposes one method per resume field."""

    def __init__(self, nlp: Language):
        self.nlp = nlp

    # ---- contact details -------------------------------------------------------
    def extract_email(self, text: str) -> str | None:
        match = P.EMAIL_RE.search(text)
        return match.group(0).lower() if match else None

    def extract_phone(self, text: str) -> str | None:
        for match in P.PHONE_RE.finditer(text):
            digits = re.sub(r"\D", "", match.group(0))
            if 10 <= len(digits) <= 13:
                prefix = "+" if "+" in match.group(0) else ""
                return prefix + digits
        return None

    def extract_name(self, text: str, header_lines: list[str] | None = None) -> str | None:
        lines = header_lines or [l.strip() for l in text.splitlines() if l.strip()][:8]
        for line in lines[:8]:
            line = re.sub(r"^(?:name\s*:\s*)", "", line, flags=re.IGNORECASE).strip()
            words = line.split()
            lower = {w.lower().strip(".,") for w in words}
            if not 2 <= len(words) <= 4 or lower & (NAME_BLOCKLIST | P.JOB_TITLE_WORDS):
                continue
            if any(ch.isdigit() or ch in "@:/" for ch in line):
                continue
            if all(re.fullmatch(r"[A-Za-z][A-Za-z'.-]*", w) for w in words):
                return " ".join(w.capitalize() if w.isupper() else w for w in words)
        # Fallback: statistical NER on the top of the document.
        if self.nlp.has_pipe("ner"):
            for ent in self.nlp(text[:400]).ents:
                if ent.label_ == "PERSON" and len(ent.text.split()) >= 2:
                    return ent.text.strip()
        return None

    def extract_location(self, text: str) -> str | None:
        head = text[:700]
        label = re.search(r"(?:location|address|city)\s*:\s*([^\n|]+)", head, re.IGNORECASE)
        if label:
            return label.group(1).strip(" ,")
        doc = self.nlp(head)
        for ent in doc.ents:
            if ent.label_ == "CITY":
                # [ \t] (not \s) so the match cannot continue onto the next line
                after = re.match(r",[ \t]*([A-Z][A-Za-z]+(?:[ \t][A-Z][A-Za-z]+)?)", head[ent.end_char:])
                return f"{ent.text.title()}, {after.group(1)}" if after else ent.text.title()
        for ent in doc.ents:
            if ent.label_ == "GPE":
                return ent.text
        return None

    # ---- education -------------------------------------------------------------
    def extract_education(self, lines: list[str]) -> list[dict]:
        """Each degree mention becomes one record with the nearest university and year."""
        results: list[dict] = []
        seen: set[tuple] = set()
        for i, line in enumerate(lines):
            match = P.DEGREE_RE.search(line)
            if not match:
                continue
            window = lines[i:i + 3]  # the degree line and the next two lines
            university = self._find_university(window)
            year = self._find_graduation_year(window)
            degree = match.group(0).strip(" ,.-(")
            key = (degree.lower(), (university or "").lower(), year)
            if key not in seen:
                seen.add(key)
                results.append({"degree": degree, "university": university, "graduation_year": year})
        return results

    @staticmethod
    def _find_university(window: list[str]) -> str | None:
        for line in window:
            for segment in _SPLIT_SEGMENTS_RE.split(line):
                seg = segment.strip(" ,.:")
                words = {w.strip(",.:").lower() for w in seg.split()}
                if words & set(P.UNIVERSITY_KEYWORDS) and len(seg) < 100:
                    return seg
        return None

    @staticmethod
    def _find_graduation_year(window: list[str]) -> int | None:
        years = [int(y) for line in window for y in P.YEAR_RE.findall(line)]
        return max(years) if years else None

    # ---- work experience -------------------------------------------------------
    def extract_work_experience(self, lines: list[str]) -> list[dict]:
        """Every line that contains a date range starts a job entry."""
        header_idx = [i for i, l in enumerate(lines) if P.DATE_RANGE_RE.search(l)]
        entries: list[dict] = []
        for n, i in enumerate(header_idx):
            line = lines[i]
            match = P.DATE_RANGE_RE.search(line)
            start, end = self._range_to_dates(match)
            leftover = _clean(line.replace(match.group(0), " "))
            company, title = self._company_and_title(leftover)
            # Title / company often sit on the previous line instead.
            if (not company or not title) and i > 0 and i - 1 not in header_idx:
                prev_company, prev_title = self._company_and_title(_clean(lines[i - 1]))
                company = company or prev_company
                title = title or prev_title
            if not company and not title:
                continue
            next_boundary = header_idx[n + 1] if n + 1 < len(header_idx) else len(lines)
            body = [_clean(l) for l in lines[i + 1:next_boundary]]
            if next_boundary != len(lines) and body and not P.DATE_RANGE_RE.search(body[-1]):
                body = body[:-1] if self._looks_like_header(body[-1]) else body
            entries.append({
                "company_name": company, "designation": title,
                "start_date": start, "end_date": end,
                "is_current": end is None,
                "description": " ".join(b for b in body if b)[:1000] or None,
            })
        return entries

    @staticmethod
    def _looks_like_header(line: str) -> bool:
        words = line.lower().split()
        return len(words) <= 8 and any(w.strip(",.") in P.JOB_TITLE_WORDS for w in words)

    def _company_and_title(self, text: str) -> tuple[str | None, str | None]:
        company = title = None
        for part in (s.strip(" ,.:") for s in _SPLIT_SEGMENTS_RE.split(text)):
            if not part or len(part) > 80:
                continue
            words = {w.strip(",.").lower() for w in part.split()}
            if words & P.JOB_TITLE_WORDS and title is None:
                title = part
            elif company is None and not (words & P.JOB_TITLE_WORDS):
                company = part
        if company is None and text:  # NER fallback for unusual layouts
            for ent in self.nlp(text).ents:
                if ent.label_ == "ORG":
                    company = ent.text
                    break
        return company, title

    @staticmethod
    def _range_to_dates(match: re.Match) -> tuple[date, date | None]:
        months = {m: i + 1 for i, m in enumerate(
            ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}

        def build(month: str | None, year: str) -> date:
            return date(int(year), months.get((month or "jan")[:3].lower(), 1), 1)

        start = build(match.group("sm"), match.group("sy"))
        end = None if match.group("present") else build(match.group("em") or "dec", match.group("ey"))
        return start, end

    @staticmethod
    def calculate_years(entries: list[dict], today: date | None = None) -> float | None:
        """Sum job durations after merging overlapping periods so nothing is counted twice."""
        today = today or date.today()
        spans = sorted(
            (e["start_date"], e["end_date"] or today) for e in entries if e["start_date"]
        )
        merged: list[list[date]] = []
        for start, end in spans:
            if merged and start <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], end)
            else:
                merged.append([start, end])
        days = sum((end - start).days for start, end in merged)
        return round(days / 365.25, 1) if merged else None

    def extract_explicit_years(self, text: str) -> float | None:
        values = [float(m.group(1)) for m in P.EXPLICIT_YEARS_RE.finditer(text)]
        return max(values) if values else None

    # ---- certifications --------------------------------------------------------
    def extract_certifications(self, text: str, section_lines: list[str]) -> list[str]:
        found = [_clean(l) for l in section_lines if 3 < len(_clean(l)) <= 120]
        for ent in self.nlp(text).ents:
            if ent.label_ == "CERTIFICATION":
                if not any(ent.text.lower() in f.lower() for f in found):
                    found.append(ent.text)
        unique: list[str] = []
        for item in found:
            if item.lower() not in {u.lower() for u in unique}:
                unique.append(item)
        return unique
