"""Tests for src/normalize.py -- run: python -m pytest tests/test_normalize.py
or plain: python tests/test_normalize.py"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.normalize import (  # noqa: E402
    TAXONOMY,
    build_candidates_clean,
    canonicalize_skill,
    extract_skills_from_text,
    normalize_skills,
    parse_resume_text,
)


def test_taxonomy_size():
    assert len(TAXONOMY) >= 60


def test_alias_js():
    assert normalize_skills(["JS"]) == ["JavaScript"]


def test_alias_ml_nlp():
    assert normalize_skills(["ML", "nlp", "DL"]) == [
        "Machine Learning", "Natural Language Processing", "Deep Learning"]


def test_alias_sklearn_aws_gcp():
    assert normalize_skills(["sklearn", "AWS", "gcp", "postgres"]) == [
        "scikit-learn", "Amazon Web Services",
        "Google Cloud Platform", "PostgreSQL"]


def test_none_input():
    assert normalize_skills(None) == []


def test_number_input():
    assert normalize_skills(42) == []
    assert normalize_skills([42, 3.5, True, "Python"]) == ["Python"]


def test_nested_lists():
    assert normalize_skills([["py", ["SQL", None]], ("JS", {"skill": "Docker"})]) == [
        "Python", "SQL", "JavaScript", "Docker"]


def test_string_delimiters():
    assert normalize_skills("Python, JS; SQL | Docker\nGit") == [
        "Python", "JavaScript", "SQL", "Docker", "Git"]


def test_and_ampersand():
    assert normalize_skills("Python and SQL & Docker") == ["Python", "SQL", "Docker"]


def test_dedupe_case_insensitive():
    assert normalize_skills(["Python", "python", "PY", " python "]) == ["Python"]


def test_unknown_kept():
    assert normalize_skills(["Quantum Computing"]) == ["Quantum Computing"]


def test_empty_strings():
    assert normalize_skills(["", "  ", None]) == []


def test_canonicalize_none_number():
    assert canonicalize_skill(None) is None
    assert canonicalize_skill(7) is None


def test_go_not_google():
    skills = extract_skills_from_text("Google Analytics and good teamwork")
    assert "Go" not in skills


def test_go_real():
    assert "Go" in extract_skills_from_text("Built APIs in Go and Python.")


def test_golang_alias():
    assert "Go" in extract_skills_from_text("golang microservices")


def test_cpp():
    assert "C++" in extract_skills_from_text("C++17 systems programming")


def test_csharp_dotnet():
    skills = extract_skills_from_text("C# with ASP.NET Core")
    assert "C#" in skills and ".NET" in skills


def test_no_false_c():
    # plain letter C in text should not invent skills
    assert extract_skills_from_text("Grade C student, section B") == []


def test_longest_match_wins():
    skills = extract_skills_from_text("Machine Learning engineer")
    assert skills == ["Machine Learning"]


def test_parse_full_resume():
    result = parse_resume_text(
        "Ayesha Ahmed\nayesha@example.com\n5 years of experience\n"
        "Skills: Python, FastAPI, sklearn, Docker")
    assert result["name"] == "Ayesha Ahmed"
    assert result["email"] == "ayesha@example.com"
    assert result["years_experience"] == 5
    assert result["skills"] == ["Python", "FastAPI", "scikit-learn", "Docker"]


def test_parse_name_label():
    result = parse_resume_text("Name: Bilal Brown\nbilal@test.io\n3 yrs experience, SQL")
    assert result["name"] == "Bilal Brown"
    assert result["years_experience"] == 3


def test_parse_years_variants():
    assert parse_resume_text("10+ years experience")["years_experience"] == 10
    assert parse_resume_text("Experience: 4 years")["years_experience"] == 4
    assert parse_resume_text("2.5 years of experience")["years_experience"] == 2.5


def test_parse_empty_none():
    for bad in ("", None):
        result = parse_resume_text(bad)
        assert result == {"name": None, "email": None,
                          "years_experience": None, "skills": []}


def test_parse_no_email_no_name():
    result = parse_resume_text("skills python sql docker")
    assert result["email"] is None
    assert "Python" in result["skills"]


def test_email_lowercased():
    assert parse_resume_text("Contact: Foo.Bar@Example.COM")["email"] == "foo.bar@example.com"


def test_candidates_clean():
    rows = build_candidates_clean()
    assert len(rows) == 30
    assert all(isinstance(r["skills"], list) and r["skills"] for r in rows)
    # NLP alias canonicalised in cleaned output
    all_skills = {s for r in rows for s in r["skills"]}
    assert "Natural Language Processing" in all_skills
    assert "NLP" not in all_skills
    path = Path(__file__).resolve().parents[1] / "data/processed/candidates_clean.json"
    assert json.loads(path.read_text()) == rows


def test_deterministic():
    raw = ["JS", ["py", "ML"], "sql, docker"]
    assert normalize_skills(raw) == normalize_skills(raw)


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print(f"PASS {name}")
        except AssertionError as exc:
            failed += 1
            print(f"FAIL {name}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} passed")
    sys.exit(1 if failed else 0)
