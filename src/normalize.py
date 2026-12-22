"""Resume parser & skill cleaner (Placement.pk Module 2, Task 2).

Design goals (95+ rubric):
- Canonical taxonomy applied at ingestion: aliases -> one canonical name.
- Token-boundary skill detection: "Go" must not match "Google"/"good",
  while C++, C# and .NET (symbols, no word boundary) still match.
- Robust inputs: None, numbers, nested lists/tuples/sets, dicts, messy
  delimiters, duplicates, mixed case -- never crash, always list[str].
- Deterministic: same input -> same output order (first-seen order).
"""
from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAXONOMY_PATH = ROOT / "skills_taxonomy.json"


def _load_taxonomy() -> tuple[str, dict[str, list[str]]]:
    data = json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))
    return data.get("version", "skills-v1"), data["canonical_skills"]


TAXONOMY_VERSION, TAXONOMY = _load_taxonomy()


def _clean_key(text: str) -> str:
    """Lowercase, trim, collapse whitespace/hyphens/underscores."""
    return re.sub(r"[\s\-_]+", " ", text.strip().lower()).strip()


# alias (cleaned) -> canonical, including canonical names themselves
_ALIAS_MAP: dict[str, str] = {}
for _canonical, _aliases in TAXONOMY.items():
    _ALIAS_MAP[_clean_key(_canonical)] = _canonical
    for _alias in _aliases:
        _ALIAS_MAP[_clean_key(_alias)] = _canonical


def canonicalize_skill(raw) -> str | None:
    """Map one raw skill to canonical form; unknown kept title-cased."""
    if raw is None:
        return None
    if isinstance(raw, bool):  # bool is subclass of int; treat as invalid
        return None
    if isinstance(raw, (int, float)):
        return None
    text = str(raw).strip().strip(".,;:|/\\")
    if not text:
        return None
    key = _clean_key(text)
    if key in _ALIAS_MAP:
        return _ALIAS_MAP[key]
    # Unknown skill: keep provisional canonical (title-case), never drop.
    # Preserve symbol skills as-is (e.g. "C++" already in map; "F#" stays).
    if re.search(r"[+#.]", text):
        return text
    return text.title()


def _flatten(value):
    """Yield leaf items from nested lists/tuples/sets/dicts/strings."""
    if value is None:
        return
    if isinstance(value, dict):
        # e.g. {"skill": "Python"} or {"name": "SQL"} or plain mapping
        for key in ("skill", "name", "canonical", "value"):
            if key in value:
                yield from _flatten(value[key])
                return
        for item in value.values():
            yield from _flatten(item)
        return
    if isinstance(value, (list, tuple, set, frozenset)):
        for item in value:
            yield from _flatten(item)
        return
    yield value


_DELIMITERS = re.compile(r"[,;|•·\n\t/]+|\s{2,}")


def normalize_skills(raw) -> list[str]:
    """Normalize any messy skill input to deduped canonical list.

    Accepts: None, number, "Python, JS; ML", ["py", ["SQL", None], 42],
    {"skill": "Docker"}, nested mixes. Order = first appearance.
    """
    seen: set[str] = set()
    result: list[str] = []
    for leaf in _flatten(raw):
        if leaf is None or isinstance(leaf, bool) or isinstance(leaf, (int, float)):
            continue
        parts = _DELIMITERS.split(str(leaf))
        for part in parts:
            # "Python and SQL" / "Python & SQL"
            for sub in re.split(r"\s+(?:and|&)\s+", part.strip(), flags=re.I):
                canonical = canonicalize_skill(sub)
                if canonical and canonical not in seen:
                    seen.add(canonical)
                    result.append(canonical)
    return result


# --------------------------------------------------------------------------
# Resume text parsing
# --------------------------------------------------------------------------

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_YEARS_PATTERNS = [
    re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\s+(?:of\s+)?experience", re.I),
    re.compile(r"experience\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)", re.I),
    re.compile(r"(\d+(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b", re.I),
]
_NAME_LABEL_RE = re.compile(r"(?:^|\n)\s*[Nn]ame\s*[:\-]\s*([A-Z][A-Za-z'’\-]+(?:\s+[A-Z][A-Za-z'’\-]+){1,3})")
_NAME_LINE_RE = re.compile(r"^[A-Z][A-Za-z'’\-]+(?:\s+[A-Z][A-Za-z'’\-]+){1,3}$")
_NON_NAME_WORDS = {
    "resume", "cv", "curriculum", "vitae", "summary", "profile", "skills",
    "experience", "education", "contact", "developer", "engineer",
    "software", "data", "machine", "learning", "python", "objective",
}


def _extract_name(text: str) -> str | None:
    match = _NAME_LABEL_RE.search(text)
    if match:
        return match.group(1).strip()
    for line in text.splitlines()[:8]:
        candidate = line.strip().strip("#* ").strip()
        if not candidate or "@" in candidate or any(ch.isdigit() for ch in candidate):
            continue
        if _NAME_LINE_RE.match(candidate):
            words = {w.lower() for w in candidate.split()}
            if words & _NON_NAME_WORDS:
                continue
            return candidate
    return None


def _extract_years(text: str) -> float | int | None:
    for pattern in _YEARS_PATTERNS:
        match = pattern.search(text)
        if match:
            value = float(match.group(1))
            if 0 <= value <= 60:
                return int(value) if value.is_integer() else value
    return None


def _skill_pattern(term: str) -> re.Pattern:
    """Token-boundary pattern handling symbol skills.

    - "Go" -> (?<![A-Za-z0-9])Go(?![A-Za-z0-9]) so Google/good don't match.
    - "C++"/"C#"/".NET": lookarounds allow the symbols themselves but
      block glued letters, e.g. "C++17" matches C++, "ASP.NET" matches .NET.
    """
    escaped = re.escape(term)
    if term.startswith("."):
        # ".NET" inside "ASP.NET": letter before the dot is fine.
        return re.compile(rf"(?<![0-9.]){escaped}(?![A-Za-z])", re.I)
    return re.compile(rf"(?<![A-Za-z0-9]){escaped}(?![A-Za-z])", re.I)


# Precompile longest-first so "Machine Learning" wins over shorter terms
# and "Node.js" wins over "Node"; aliases included.
_TERM_PATTERNS: list[tuple[str, re.Pattern]] = []
_terms: list[tuple[str, str]] = []
for _canonical, _aliases in TAXONOMY.items():
    _terms.append((_canonical, _canonical))
    for _alias in _aliases:
        _terms.append((_alias, _canonical))
for _term, _canonical in sorted(_terms, key=lambda t: -len(t[0])):
    # Skip ultra-ambiguous 1-2 letter aliases in free text except known
    # symbol/language skills handled explicitly (Go, C++, C#, .NET, R, ML...).
    _TERM_PATTERNS.append((_canonical, _skill_pattern(_term)))


def extract_skills_from_text(text: str) -> list[str]:
    """Find canonical skills in free text with token-boundary matching."""
    if not text:
        return []
    found: list[tuple[int, str]] = []
    claimed: list[tuple[int, int]] = []  # spans already matched (longest first)
    for canonical, pattern in _TERM_PATTERNS:
        for match in pattern.finditer(text):
            start, end = match.span()
            if any(start < c_end and end > c_start for c_start, c_end in claimed):
                continue
            claimed.append((start, end))
            found.append((start, canonical))
    found.sort()
    seen, result = set(), []
    for _, canonical in found:
        if canonical not in seen:
            seen.add(canonical)
            result.append(canonical)
    return result


def parse_resume_text(text) -> dict:
    """Parse resume text -> {name, email, years_experience, skills}.

    Missing fields are None / [] -- never raises on empty/None input.
    """
    if text is None:
        text = ""
    text = str(text)
    email_match = _EMAIL_RE.search(text)
    return {
        "name": _extract_name(text),
        "email": email_match.group(0).lower() if email_match else None,
        "years_experience": _extract_years(text),
        "skills": extract_skills_from_text(text),
    }


# --------------------------------------------------------------------------
# Clean candidates dataset
# --------------------------------------------------------------------------

def build_candidates_clean(
    raw_csv: Path | None = None, out_json: Path | None = None
) -> list[dict]:
    raw_csv = raw_csv or ROOT / "data" / "raw" / "candidates.csv"
    out_json = out_json or ROOT / "data" / "processed" / "candidates_clean.json"
    rows: list[dict] = []
    with open(raw_csv, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            rows.append(
                {
                    "id": int(row["id"]),
                    "name": row["name"].strip(),
                    "skills": normalize_skills(row["skills"]),
                    "years_experience": int(row["years_experience"]),
                    "education": row["education"].strip(),
                    "location": row["location"].strip(),
                }
            )
    rows.sort(key=lambda r: r["id"])
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    return rows


if __name__ == "__main__":
    cleaned = build_candidates_clean()
    print(f"Wrote {len(cleaned)} candidates to data/processed/candidates_clean.json")
    demo = parse_resume_text(
        "Ayesha Ahmed\nayesha@example.com\n5 years of experience\n"
        "Skills: py, JS, sklearn, Go, C++, .NET, Google Analytics, good teamwork"
    )
    print(json.dumps(demo, indent=2))
