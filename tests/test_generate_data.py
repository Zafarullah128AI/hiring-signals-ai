"""Basic checks for the generated sample data.

Run from the repo root:
    python -m pytest tests/          (if pytest is installed)
or
    python tests/test_generate_data.py
"""

import csv
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
sys.path.insert(0, str(BASE_DIR / "src"))

import generate_data  # noqa: E402


def read_rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_candidates_shape_and_columns():
    rows = read_rows(RAW_DIR / "candidates.csv")
    assert len(rows) == 30, f"expected 30 candidates, got {len(rows)}"
    assert list(rows[0].keys()) == [
        "id", "name", "skills", "years_experience", "education", "location",
    ]
    for row in rows:
        assert 3 <= len(row["skills"].split(",")) <= 6
        assert 0 <= int(row["years_experience"]) <= 10
        assert row["education"] in {"BS", "MS", "PhD"}


def test_jobs_shape_and_columns():
    rows = read_rows(RAW_DIR / "jobs.csv")
    assert len(rows) == 10, f"expected 10 jobs, got {len(rows)}"
    assert list(rows[0].keys()) == [
        "id", "title", "required_skills", "seniority", "location",
    ]
    for row in rows:
        assert 3 <= len(row["required_skills"].split(",")) <= 5


def test_generation_is_deterministic():
    import random

    rng_a = random.Random(generate_data.SEED)
    candidates_a = generate_data.generate_candidates(rng_a)
    jobs_a = generate_data.generate_jobs(rng_a)

    rng_b = random.Random(generate_data.SEED)
    candidates_b = generate_data.generate_candidates(rng_b)
    jobs_b = generate_data.generate_jobs(rng_b)

    assert candidates_a == candidates_b
    assert jobs_a == jobs_b


if __name__ == "__main__":
    test_candidates_shape_and_columns()
    test_jobs_shape_and_columns()
    test_generation_is_deterministic()
    print("All tests passed.")
