"""Keyword-based technical skill extraction."""
import re
from functools import lru_cache

from app.nlp.patterns import SKILL_ALIASES


_ALIAS_TO_CANONICAL: dict[str, str] = {}
for _canonical, _names in SKILL_ALIASES.items():
    _ALIAS_TO_CANONICAL[_canonical.lower()] = _canonical
    for _name in _names:
        _ALIAS_TO_CANONICAL.setdefault(_name.lower(), _canonical)


def canonical_skill(name: str) -> str:
    """Map a user-typed skill ("dotnet", "c sharp", "k8s") to its stored name (".NET", "C#")."""
    cleaned = name.strip()
    return _ALIAS_TO_CANONICAL.get(cleaned.lower(), cleaned)


@lru_cache
def get_skill_extractor() -> "SkillExtractor":
    """Shared instance so the regular expressions are compiled only once."""
    return SkillExtractor()


class SkillExtractor:
    """Finds known skills in text and returns their canonical names.

    Each alias becomes a regular expression with boundaries so that "java" does not
    match inside "javascript", and "c#" / ".net" / "node.js" are handled correctly.
    """

    def __init__(self, aliases: dict[str, list[str]] | None = None):
        self._aliases = aliases or SKILL_ALIASES
        self._compiled: list[tuple[str, re.Pattern]] = []
        for canonical, names in self._aliases.items():
            # Longest alias first is not needed: we only test "is it present".
            alternatives = "|".join(re.escape(n) for n in sorted(set(names + [canonical.lower()]), key=len, reverse=True))
            pattern = re.compile(rf"(?<![\w#+.])(?:{alternatives})(?![\w#+])", re.IGNORECASE)
            self._compiled.append((canonical, pattern))

    def extract(self, text: str) -> list[str]:
        found = [name for name, pattern in self._compiled if pattern.search(text)]
        return sorted(found, key=str.lower)
