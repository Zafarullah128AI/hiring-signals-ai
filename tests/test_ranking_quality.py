"""Automated ranking-quality gate (Module 5, Task 1).

Deterministic fixture: 10 candidate profiles with known expected
ranking for one target job. CI runs this on every push/PR; any drift
in top-3 order, tie-breaking, mandatory caps or the frozen golden
snapshot turns the build red.
"""
import json
from pathlib import Path

import pytest

from src.hybrid_match import match

JOB = {"title": "Backend Python Developer", "seniority": "Junior",
       "required_skills": ["Python", "FastAPI", "SQL", "PostgreSQL",
                           "REST APIs"],
       "mandatory_skills": ["Python", "FastAPI"],
       "preferred_skills": ["Docker", "Redis"],
       "min_years_experience": 1}

# id, skills, years — ordered strongest to weakest by construction.
PROFILES = [
    ("cand-01", ["Python", "FastAPI", "SQL", "PostgreSQL", "REST APIs",
                 "Docker", "Redis"], 2),
    ("cand-02", ["Python", "FastAPI", "SQL", "PostgreSQL", "REST APIs",
                 "Docker"], 2),
    ("cand-03", ["Python", "FastAPI", "SQL", "REST APIs", "Docker"], 1),
    ("cand-04", ["Python", "FastAPI", "SQL"], 2),
    ("cand-05", ["Python", "Flask", "SQL", "PostgreSQL", "REST APIs"], 2),
    ("cand-06", ["Python", "FastAPI"], 1),
    ("cand-07", ["Python", "SQL", "PostgreSQL", "REST APIs", "Docker"], 3),
    ("cand-08", ["Java", "Spring Boot", "SQL", "PostgreSQL"], 3),
    ("cand-09", ["JavaScript", "React", "HTML", "CSS"], 2),
    ("cand-10", ["Excel", "Word"], 0),
]


def rank(profiles=PROFILES):
    scored = []
    for cid, skills, years in profiles:
        result = match({"skills": skills, "years_experience": years}, JOB)
        scored.append({"candidate_id": cid, "score": result["score"],
                       "cap_applied": result["cap_applied"],
                       "capped": result["cap_applied"] is not None,
                       "missing_mandatory": result["missing_mandatory"]})
    # Deterministic: score desc, candidate_id asc breaks exact ties.
    return sorted(scored, key=lambda r: (-r["score"], r["candidate_id"]))


@pytest.fixture(scope="module")
def ranking():
    return rank()


def test_fixture_has_10_profiles(ranking):
    assert len(ranking) == 10
    assert len({r["candidate_id"] for r in ranking}) == 10


def test_top3_order(ranking):
    assert [r["candidate_id"] for r in ranking[:3]] == \
        ["cand-01", "cand-02", "cand-03"]


def test_scores_monotonic_and_bounded(ranking):
    scores = [r["score"] for r in ranking]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= s <= 100 for s in scores)


def test_exact_ties_break_by_candidate_id():
    twins = [("cand-b", ["Python", "FastAPI", "SQL"], 2),
             ("cand-a", ["Python", "FastAPI", "SQL"], 2),
             ("cand-c", ["Python", "FastAPI", "SQL"], 2)]
    ranked = rank(twins)
    assert len({r["score"] for r in ranked}) == 1  # exact tie
    assert [r["candidate_id"] for r in ranked] == \
        ["cand-a", "cand-b", "cand-c"]
    assert rank(list(reversed(twins))) == ranked  # input order irrelevant


def test_mandatory_gap_caps_at_49_with_flag(ranking):
    by_id = {r["candidate_id"]: r for r in ranking}
    cand07 = by_id["cand-07"]  # strong stack, FastAPI (mandatory) missing
    assert cand07["missing_mandatory"] == ["FastAPI"]
    assert cand07["score"] <= 49.0
    assert cand07["cap_applied"] == 49.0
    assert cand07["capped"] is True


def test_all_mandatory_missing_caps_harder(ranking):
    by_id = {r["candidate_id"]: r for r in ranking}
    for cid in ("cand-08", "cand-09", "cand-10"):
        assert by_id[cid]["score"] <= 29.0
        assert by_id[cid]["capped"] is True


def test_no_mandatory_gap_no_cap(ranking):
    by_id = {r["candidate_id"]: r for r in ranking}
    assert by_id["cand-01"]["capped"] is False
    assert by_id["cand-01"]["score"] > 90


def test_golden_regression_snapshot(ranking):
    golden_path = Path(__file__).with_name("golden_ranking.json")
    golden = json.loads(golden_path.read_text())
    actual = [{"candidate_id": r["candidate_id"], "score": r["score"],
               "cap_applied": r["cap_applied"]} for r in ranking]
    assert actual == golden, (
        "Ranking drift vs frozen golden snapshot. If this change is "
        "intentional, review the diff and regenerate golden_ranking.json "
        "in the same PR.")
