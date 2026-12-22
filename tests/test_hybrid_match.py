"""Module 3 Task 1 tests: hybrid matching. Run: python tests/test_hybrid_match.py"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.hybrid_match import (WEIGHTS, evaluate, keyword_score, match,
                              semantic_similarity, seniority_fit)

JOB = {"title": "Backend Python Developer", "seniority": "Junior",
       "required_skills": ["Python", "FastAPI", "SQL", "PostgreSQL", "REST APIs"],
       "mandatory_skills": ["Python", "FastAPI"],
       "preferred_skills": ["Docker", "Redis"], "min_years_experience": 1}
STRONG = {"skills": ["Python", "FastAPI", "SQL", "PostgreSQL", "REST APIs", "Docker"],
          "years_experience": 2}


def test_weights_sum_and_values():
    assert WEIGHTS == {"keyword": 0.5, "semantic_tfidf": 0.3, "seniority": 0.2}
    assert abs(sum(WEIGHTS.values()) - 1.0) < 1e-9

def test_perfect_match_high():
    assert match(STRONG, JOB)["score"] >= 90

def test_score_range_and_breakdown_sums():
    for cand in (STRONG, {"skills": [], "years_experience": 0},
                 {"skills": ["Java"], "years_experience": 9}):
        r = match(cand, JOB)
        assert 0 <= r["score"] <= 100
        assert abs(sum(r["breakdown"].values()) - r["score"]) < 0.011

def test_matched_missing_reported():
    r = match({"skills": ["Python", "SQL"], "years_experience": 2}, JOB)
    assert r["matched_skills"] == ["Python", "SQL"]
    assert "FastAPI" in r["missing_skills"] and r["missing_mandatory"] == ["FastAPI"]

def test_mandatory_cap():
    r = match({"skills": ["SQL", "PostgreSQL", "REST APIs", "Docker", "Redis"],
               "years_experience": 2}, JOB)
    assert r["score"] <= 29 and r["cap_applied"] == 29

def test_one_mandatory_missing_cap49():
    r = match({"skills": ["Python", "SQL", "PostgreSQL", "REST APIs"],
               "years_experience": 2}, JOB)
    assert r["score"] <= 49

def test_java_never_beats_python():
    java = match({"skills": ["Java", "Spring Boot", "SQL", "PostgreSQL"],
                  "years_experience": 3}, JOB)
    python = match({"skills": ["Python", "FastAPI", "SQL"], "years_experience": 1}, JOB)
    assert java["score"] < python["score"] and java["score"] <= 29

def test_javascript_is_not_java_or_python():
    r = match({"skills": ["JavaScript", "React", "HTML"], "years_experience": 3}, JOB)
    assert "Python" in r["missing_mandatory"] and r["score"] <= 29

def test_fastapi_flask_adjacency_partial():
    flask = match({"skills": ["Python", "Flask", "SQL", "PostgreSQL", "REST APIs"],
                   "years_experience": 2}, JOB)
    none = match({"skills": ["Python", "SQL", "PostgreSQL", "REST APIs"],
                  "years_experience": 2}, JOB)
    assert flask["adjacent_matches"][0]["via"] == "Flask"
    assert flask["components"]["keyword"] > none["components"]["keyword"]
    assert "FastAPI" in flask["missing_skills"]  # partial, not matched

def test_adjacency_not_double_counted():
    r = match({"skills": ["MySQL"], "years_experience": 3}, JOB)
    assert len(r["adjacent_matches"]) == 1

def test_aliases_canonicalized():
    r = match({"skills": ["py", "fast-api", "postgres"], "years_experience": 2}, JOB)
    assert {"Python", "FastAPI", "PostgreSQL"} <= set(r["matched_skills"])

def test_semantic_bounds_and_identity():
    assert semantic_similarity(["Python"], ["Python"]) == 1.0
    assert semantic_similarity([], ["Python"]) == 0.0
    assert 0 <= semantic_similarity(["Flask"], ["FastAPI", "Python"]) <= 1

def test_semantic_related_beats_unrelated():
    assert semantic_similarity(["Machine Learning", "Python"],
                               ["Machine Learning", "scikit-learn"]) > \
           semantic_similarity(["Excel", "Communication"],
                               ["Machine Learning", "scikit-learn"])

def test_seniority_bands():
    assert seniority_fit(0, "Intern") == 1.0
    assert seniority_fit(2, "Junior") == 1.0
    assert seniority_fit(0, "Senior") == 0.0
    assert 0.55 <= seniority_fit(15, "Intern") < 1.0

def test_fresh_vs_senior_guardrail_cap():
    job = dict(JOB, seniority="Senior", min_years_experience=5)
    r = match(dict(STRONG, years_experience=0), job)
    assert r["score"] <= 59 and "seniority" in r["cap_reason"]

def test_overqualified_mild_not_rejected():
    r = match(dict(STRONG, years_experience=12), dict(JOB, seniority="Intern"))
    assert r["score"] >= 70

def test_empty_and_weird_input_never_crashes():
    for cand, job in [(None, None), ({}, {}),
                      ({"skills": [None, 42, ["Python"]], "years_experience": "x"}, JOB),
                      ({"skills": "Python, FastAPI"}, {"required_skills": "Python"})]:
        r = match(cand, job)
        assert 0 <= r["score"] <= 100 and r["explanation"]

def test_no_proxy_features():
    a = match(dict(STRONG, education="BS", location="Karachi", name="A"), JOB)
    b = match(dict(STRONG, education="PhD", location="Lahore", name="B"), JOB)
    assert a["score"] == b["score"]

def test_deterministic():
    assert match(STRONG, JOB) == match(STRONG, JOB)

def test_keyword_baseline_exact_only():
    assert keyword_score(["Python", "Flask"], JOB) == 0.2
    assert keyword_score([], JOB) == 0.0

def test_explanation_human_readable():
    text = " ".join(match(STRONG, JOB)["explanation"])
    assert "Matched" in text and "Seniority" in text

def test_golden_evaluation_beats_baseline():
    pairs = json.loads((ROOT / "data/eval/golden_set.json").read_text())["pairs"]
    result = evaluate(pairs)
    macro = result["macro_average_by_family"]
    assert macro["hybrid"]["ndcg@10"] >= macro["keyword_baseline"]["ndcg@10"]
    assert macro["hybrid"]["precision@10"] >= macro["keyword_baseline"]["precision@10"]
    assert macro["hybrid"]["ndcg@5"] >= 0.95

def test_golden_label_ordering_means():
    pairs = json.loads((ROOT / "data/eval/golden_set.json").read_text())["pairs"]
    means = {}
    for label in range(4):
        scores = [match(p["candidate"], p["job"])["score"]
                  for p in pairs if p["label"] == label]
        means[label] = sum(scores) / len(scores)
    assert means[3] > means[2] > means[1] > means[0]

def test_hard_negatives_stay_low():
    pairs = json.loads((ROOT / "data/eval/golden_set.json").read_text())["pairs"]
    hard = [match(p["candidate"], p["job"])["score"] for p in pairs
            if "hard_negative" in p["slice_tags"]]
    assert max(hard) <= 49 and sum(hard) / len(hard) < 35


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn(); print("PASS", name)
            except AssertionError as e:
                failures += 1; print("FAIL", name, e)
    print("ALL PASS" if not failures else f"{failures} FAILURES")
    raise SystemExit(1 if failures else 0)
