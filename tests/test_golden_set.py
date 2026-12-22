"""Tests for data/eval/golden_set.json -- Module 2 Task 3.
Run: python -m pytest tests/test_golden_set.py  OR  python tests/test_golden_set.py"""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DOC = json.loads((ROOT / "data/eval/golden_set.json").read_text(encoding="utf-8"))
PAIRS = DOC["pairs"]
TAXONOMY = json.loads((ROOT / "skills_taxonomy.json").read_text(encoding="utf-8"))["canonical_skills"]


def test_exactly_120_pairs():
    assert DOC["pair_count"] == 120 and len(PAIRS) == 120


def test_unique_ids():
    assert len({p["pair_id"] for p in PAIRS}) == 120
    assert len({p["candidate"]["candidate_id"] for p in PAIRS}) == 120


def test_four_role_families_30_each():
    counts = Counter(p["role_family"] for p in PAIRS)
    assert len(counts) == 4 and set(counts.values()) == {30}


def test_label_distribution():
    counts = Counter(p["label"] for p in PAIRS)
    assert counts == {3: 24, 2: 32, 1: 36, 0: 28}
    for fam in DOC["role_families"]:
        fc = Counter(p["label"] for p in PAIRS if p["role_family"] == fam)
        assert fc == {3: 6, 2: 8, 1: 9, 0: 7}, fam


def test_labels_valid_and_named():
    names = {0: "irrelevant", 1: "weak", 2: "good", 3: "excellent"}
    for p in PAIRS:
        assert p["label"] in names and p["label_name"] == names[p["label"]]
        assert p["rationale"] and p["boundary_rule"]


def test_slice_minimums():
    tags = Counter(t for p in PAIRS for t in p["slice_tags"])
    assert tags["hard_negative"] >= 12
    assert tags["sparse_profile"] >= 12
    assert tags["fresh_graduate"] >= 16
    assert tags["seniority_guardrail"] >= 16
    assert tags["alias_variant"] >= 8


def test_skills_are_canonical():
    for p in PAIRS:
        for s in (p["candidate"]["skills"] + p["job"]["required_skills"]
                  + p["job"]["mandatory_skills"] + p["job"]["preferred_skills"]):
            assert s in TAXONOMY, (p["pair_id"], s)


def test_coverage_consistent():
    for p in PAIRS:
        req = p["job"]["required_skills"]
        matched = [s for s in req if s in p["candidate"]["skills"]]
        assert p["matched_required"] == matched
        assert p["missing_required"] == [s for s in req if s not in matched]
        assert abs(p["required_coverage"] - round(len(matched) / len(req), 2)) < 1e-9
        assert set(p["job"]["mandatory_skills"]) <= set(req)


def test_label_boundary_invariants():
    for p in PAIRS:
        tags = set(p["slice_tags"])
        if p["label"] == 3:
            assert p["required_coverage"] >= 0.9
            assert all(m in p["candidate"]["skills"] for m in p["job"]["mandatory_skills"])
            assert "seniority_guardrail" not in tags and "sparse_profile" not in tags
        if p["label"] == 0:
            assert p["required_coverage"] < 0.6
        if "hard_negative" in tags:
            assert p["label"] <= 1
        if "sparse_profile" in tags:
            assert len(p["candidate"]["skills"]) <= 2 and p["label"] <= 2


def test_seniority_guardrail_cases():
    sg = [p for p in PAIRS if "seniority_guardrail" in p["slice_tags"]]
    junior_vs_senior = [p for p in sg if p["job"]["seniority"] == "Senior"
                        and p["candidate"]["years_experience"] == 0]
    overqualified = [p for p in sg if p["job"]["seniority"] == "Intern"
                     and p["candidate"]["years_experience"] >= 8]
    assert len(junior_vs_senior) == 8 and all(p["label"] <= 1 for p in junior_vs_senior)
    assert len(overqualified) == 8 and all(p["label"] <= 2 for p in overqualified)


def test_fresh_graduates_present():
    fg = [p for p in PAIRS if "fresh_graduate" in p["slice_tags"]]
    assert all(p["candidate"]["years_experience"] <= 1 for p in fg)
    assert any(p["label"] >= 2 for p in fg)  # fresh grads can still be good/excellent


def test_synthetic_no_pii():
    text = json.dumps(DOC)
    assert DOC["synthetic"] is True
    assert "@" not in text  # no emails / personal data


def test_sha256_matches_docs():
    digest = hashlib.sha256(
        (ROOT / "data/eval/golden_set.json").read_bytes()).hexdigest()
    docs = (ROOT / "docs/golden_evaluation_set.md").read_text(encoding="utf-8")
    assert digest in docs, "docs must record the current golden set SHA-256"


def test_deterministic_regeneration():
    before = (ROOT / "data/eval/golden_set.json").read_bytes()
    from src.generate_golden_set import build
    build()
    assert (ROOT / "data/eval/golden_set.json").read_bytes() == before


if __name__ == "__main__":
    failures = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                fn(); print("PASS", name)
            except AssertionError as e:
                failures += 1; print("FAIL", name, e)
    print("%s" % ("ALL PASS" if not failures else "%d FAILURES" % failures))
    raise SystemExit(1 if failures else 0)
