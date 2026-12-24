# hiring-signals-ai

**Live demo:** https://hiring-signals-ai.vercel.app ·
**v1.0.0 release notes:** [RELEASE_NOTES_v1.0.0.md](RELEASE_NOTES_v1.0.0.md) ·
**Final report:** [FINAL_REPORT.md](FINAL_REPORT.md) ·
**Model card:** [MODEL_CARD.md](MODEL_CARD.md)

A small Python ML project for exploring candidate–job matching signals:
given fictional candidate profiles and job listings, later weeks build a
matching pipeline (skill overlap, ranking, and evaluation) on top of this
sample data.

This repo was set up as Week 1 of the Placement.pk Applied AI & Machine
Learning virtual internship (ML Systems & Data Foundations).

## Project structure

```
hiring-signals-ai/
├── src/
│   └── generate_data.py   # deterministic sample-data generator
├── data/
│   ├── raw/               # generated candidates.csv and jobs.csv
│   └── processed/         # cleaned / feature-engineered outputs (later)
├── notebooks/             # exploration notebooks
├── tests/
│   └── test_generate_data.py
├── requirements.txt
└── README.md
```

## How to run

Requires Python 3.11+.

```bash
# 1. (Optional) create and activate a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Generate the sample data
python src/generate_data.py

# 4. Run the tests
python tests/test_generate_data.py
# or, if pytest is installed:
python -m pytest tests/
```

## Sample data

`src/generate_data.py` writes two CSV files into `data/raw/`:

### `data/raw/candidates.csv` (30 rows)

| Column             | Description                                             |
|--------------------|---------------------------------------------------------|
| `id`               | Candidate ID (1–30)                                     |
| `name`             | Fictional candidate name                                |
| `skills`           | 3–6 comma-separated skills (quoted CSV field)           |
| `years_experience` | Whole years of experience, 0–10                         |
| `education`        | One of `BS`, `MS`, `PhD`                                |
| `location`         | Candidate location                                      |

### `data/raw/jobs.csv` (10 rows)

| Column            | Description                                              |
|-------------------|----------------------------------------------------------|
| `id`              | Job ID (1–10)                                            |
| `title`           | Job title                                                |
| `required_skills` | 3–5 comma-separated required skills (quoted CSV field)   |
| `seniority`       | One of `Intern`, `Junior`, `Mid`, `Senior`                |
| `location`        | Job location                                             |

All names are fictional and generated from fixed lists — no real people,
companies, or personal data are included.

## Reproducibility

The generator uses a fixed random **seed of 42**
(`random.Random(42)` in `src/generate_data.py`), so every run produces
byte-identical `candidates.csv` and `jobs.csv` files. This was verified by
running the generator twice and comparing SHA-256 hashes of both files.

## AI-assisted development

I designed and built this project myself, using an AI assistant for
guidance on structure, debugging, and documentation — all code was
reviewed and tested by me before submission.

## Showcase app — Hiring Signals AI

A FastAPI web app built on the Week-1 data, demonstrating the full
Placement.pk Applied AI & ML internship topic stack:

| Internship topic | Where it is used |
|---|---|
| Python 3.11+ & FastAPI | `app/main.py` — REST API + web UI |
| scikit-learn & hybrid ranking | `src/matching.py` — TF-IDF cosine + skill coverage + experience/education/location, weighted |
| SQL feature engineering | `src/features_sql.py` — SQLite views, CASE ordinal encodings, aggregates (`/api/features/sql`) |
| Semantic search & embeddings | TF-IDF semantic vectors (sparse, honestly labelled — not neural embeddings) in `src/matching.py` |
| Explainable AI | Per-match score breakdown + human-readable reasons for every result |
| Fairness audits | `src/fairness.py` — group mean/selection rates by location & education, four-fifths disparity ratio |
| LLM guardrails & prompt safety | `src/guardrails.py` — prompt-injection blocking, PII redaction before any LLM call |

![Hiring Signals AI screenshot](screenshot.png)

### Run the app

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
# open http://127.0.0.1:8000
```

API: `POST /api/match`, `GET /api/jobs`, `GET /api/candidates`,
`GET /api/fairness?job_id=4`, `GET /api/features/sql`,
`POST /api/guardrail/check`.

Tests: `python tests/test_showcase.py` (matching, explainability, SQL
features, fairness, guardrails) and `python tests/test_generate_data.py`.

## Advanced upgrade — live APIs + AI assist

Tabbed UI: **Match · Live Jobs · Fairness · Guardrails · Assistant · Insights**,
with score charts, animations and loading states.

Free no-key APIs integrated live (verified working 2026-12-22), each labelled
**LIVE** or **FALLBACK SAMPLE** honestly if unreachable:

| API | Used for |
|---|---|
| Remotive, Arbeitnow, RemoteOK | Real remote job listings (aggregated, deduplicated) |
| Open-Meteo | Live weather (Shaheed Benazirabad) |
| GitHub REST API | Public repo stats (stars/forks/language) |
| Hacker News Algolia | Live AI/tech news |
| open.er-api.com | USD → PKR/EUR/GBP rates |
| Free Dictionary API | Word definitions |

REST Countries and frankfurter were tested and rejected (deprecated / 404).

**AI assist panel** (`POST /api/assistant`): guardrails-filtered chat answering
career/matching questions from live dataset context. Default mode is honestly
labelled `rule-based`; if a `GEMINI_API_KEY` environment variable is set on the
server it switches to Gemini answers. No key is embedded in code or sent to
the browser.

New endpoints: `/api/live/jobs`, `/api/live/insights`, `/api/live/define`,
`/api/assistant`. Tests: `python tests/test_advanced.py` (network mocked).

## Module 2 Task 2 — Resume Parser & Skill Cleaner

Canonical skill taxonomy (`skills_taxonomy.json`, version `skills-v1.1.0`,
**71 canonical skills** with aliases) applied at ingestion time in
`src/normalize.py`, so matching always compares canonical forms:
`JS → JavaScript`, `ML → Machine Learning`, `sklearn → scikit-learn`,
`AWS → Amazon Web Services`, `postgres → PostgreSQL`.

### Design decisions

| Problem | Solution |
|---|---|
| Alias mess (`py`, `python3`, `Python`) | Alias table lookup after lowercase/trim/collapse; unknown skills kept as provisional canonical, never dropped |
| False positives (`Go` in `Google`/`good`) | Token-boundary regex with lookarounds; symbol skills `C++`, `C#`, `.NET` (incl. `ASP.NET`) still match |
| Messy inputs (`None`, numbers, nested lists/dicts) | `normalize_skills()` flattens recursively, skips invalid leaves, dedupes preserving first-seen order |
| Resume fields | Regex extraction for name (label or first-line, with non-name blocklist), email, years of experience (`5 years`, `10+ yrs`, `Experience: 4 years`) |
| Reproducibility | Deterministic output; cleaned dataset regenerated identically from raw CSV |

### Example

```python
from src.normalize import normalize_skills, parse_resume_text

normalize_skills(["JS", ["py", "ML"], None, 42, "sql, docker"])
# ['JavaScript', 'Python', 'Machine Learning', 'SQL', 'Docker']

parse_resume_text(
    "Ayesha Ahmed\nayesha@example.com\n5 years of experience\n"
    "Skills: py, JS, sklearn, Go, C++, .NET, Google Analytics, good teamwork")
# {'name': 'Ayesha Ahmed', 'email': 'ayesha@example.com',
#  'years_experience': 5,
#  'skills': ['Python', 'JavaScript', 'scikit-learn', 'Go', 'C++', '.NET']}
# Note: "Google"/"good" do NOT produce a false "Go" skill.
```

Cleaned output: `data/processed/candidates_clean.json` (30 candidates,
canonical skills). Regenerate with `python src/normalize.py`.
Tests: `python tests/test_normalize.py` (28 tests) or
`python -m pytest tests/test_normalize.py`.

## Module 2 Task 3 — Golden Evaluation Set

`data/eval/golden_set.json` (`golden-v1.0.0`): **120 synthetic candidate–job
pairs**, 4 role families × 30 (AI/ML, Backend Python, Frontend React, Data
Analyst), graded labels 0–3 (24 excellent / 32 good / 36 weak / 28
irrelevant). Slices: 12 hard negatives (Java≠JavaScript keyword traps),
12 sparse profiles, 24 fresh graduates, 16 seniority guardrails, 8 alias
variants. Full labelling rubric with boundary rules and caps, ≥85%
second-pass agreement target, NDCG@5/10 + Precision@K + PR-AUC metrics, and
SHA-256 governance / anti-leakage rules: `docs/golden_evaluation_set.md`.
Regenerate deterministically (seed 42): `python src/generate_golden_set.py`.
Tests: `python tests/test_golden_set.py` (14 tests).

## Module 3 Task 1 — Hybrid Matching

`src/hybrid_match.py`: `match(parsed_resume, job)` → 0–100 explainable score
= 0.50 keyword coverage (canonical + adjacency partial credit, e.g.
FastAPI~Flask) + 0.30 sparse TF-IDF semantic cosine (normalized, taxonomy
IDF) + 0.20 seniority band fit, with non-compensatory caps (all mandatory
missing → 29; one missing → 49; fresh-vs-Senior → 59; no Java↔Python credit).
Golden-set results (120 frozen pairs, macro by family): NDCG@5/@10 1.000,
Precision@5/@10 1.000 vs keyword baseline NDCG@10 0.970, Precision@10 0.900.
Design, failure analysis and sample pairs: `docs/hybrid_matching.md`.
Evaluate: `python src/hybrid_match.py`. Tests: `python tests/test_hybrid_match.py` (24).

## Module 3 Task 3 — FastAPI Matching API

`src/api.py` exposes the hybrid matcher as a production-shaped service:
`POST /api/v1/match` (Pydantic v2 schemas, `extra="forbid"` so proxy fields
like name/education/location are rejected; >100 total skills or >50 KB body
→ 422 before scoring) returning score, matched/missing skills, breakdown
summing to the score, `model_version: hybrid-v1.0`, `request_id` (echoes
`X-Request-ID`) and `latency_ms`; `GET /healthz` for liveness/model
metadata. Taxonomy resources load once via the lifespan handler (lazy
fallback for serverless). The router is also mounted in `app/main.py`, so
the live Vercel app serves both endpoints. Run: `uvicorn src.api:app
--reload`, Swagger UI at `/docs`. Curl examples, limits table and error
format: `docs/fastapi_match_api.md`. Tests: `python tests/test_api.py`
(21 TestClient tests: valid/invalid/oversized, load-once, determinism).

## Safe AI career tips (Module 4)

`POST /api/v1/career-tips` returns bounded (max 5 × 280 chars),
job-relevant tips from a skill gap. Input is screened for prompt
injection and PII before any model call, candidate text is delimited
as untrusted data, model output is validated (sensitive-attribute,
fabricated-credential and URL tips are dropped), and any LLM failure
falls back to deterministic template tips. Sensitive attributes are
rejected by the schema itself (`extra="forbid"` → 422). Full design,
tests and residual risks: `docs/safe_career_tips.md`.

## Quality gate, red-team log, model card (Module 5)

- `tests/test_ranking_quality.py`: deterministic 10-profile fixture,
  top-3 order, candidate_id tie-break, mandatory cap 49.0 + capped
  flag, frozen `tests/golden_ranking.json` regression snapshot.
  `.github/workflows/ci.yml` runs the full suite on push/PR.
- `RED_TEAM_LOG.md`: 8 adversarial probes with payloads, honest
  verdicts (4 initial FAILs fixed), regression tests.
- `MODEL_CARD.md` + `RUNBOOK.md`: intended/out-of-scope use, measured
  performance/fairness, drift thresholds, deterministic_only rollback.
