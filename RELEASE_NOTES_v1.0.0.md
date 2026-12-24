# Hiring Signals AI — v1.0.0

**Smart Resume-to-Job Matching Assistant** · Placement.pk Applied AI & ML
Virtual Internship capstone · Zafarullah Shah

- **Live demo:** https://hiring-signals-ai.vercel.app
- **Repository:** https://github.com/Zafarullah128AI/hiring-signals-ai
- **Model card:** [MODEL_CARD.md](MODEL_CARD.md) · **Red-team log:**
  [RED_TEAM_LOG.md](RED_TEAM_LOG.md) · **Runbook:** [RUNBOOK.md](RUNBOOK.md)
- **Final report:** [FINAL_REPORT.md](FINAL_REPORT.md)

> **Human-in-the-loop decision support.** This tool ranks and explains;
> a human recruiter decides. It must never be used for automated hiring
> rejection without human review.

## The six-week journey

| Week | Built |
|---|---|
| 1 | Deterministic synthetic dataset (seed 42; 30 candidates, 10 jobs), matching-pipeline RFC, quiz |
| 2 | SQL feature engineering, resume parser + skill cleaner (71-skill canonical taxonomy, skills-v1.1.0), 120-pair golden evaluation set (SHA-256 frozen) |
| 3 | Hybrid matcher, Python lab, FastAPI service with a strict JSON contract |
| 4 | Fairness lab (four-fifths rule), safe AI career tips behind guardrails, latency/cost briefing |
| 5 | Ranking-quality tests + golden regression + CI, red-team log with fixes, model card + runbook |
| 6 | v1.0.0 release, demo walkthrough, final report, STAR reflection |

## Architecture

Deterministic hybrid scorer — **0.50 keyword skill coverage + 0.30
TF-IDF semantic similarity + 0.20 seniority fit** — with mandatory-skill
caps (all mandatory missing → 29, one missing → 49, <30% exact
coverage → 39, seniority-gap caps 59/79) and a per-signal explainable
breakdown that sums exactly to the score. No trained ML model and no
LLM in the scoring path; an optional LLM is used only for career tips,
behind input/output guardrails with a template fallback. FastAPI serves
the API and web UI; live no-key APIs (Remotive, Arbeitnow, RemoteOK,
Open-Meteo, GitHub, Hacker News) are labelled LIVE or FALLBACK SAMPLE
honestly. No API key is embedded in code or sent to the browser.

## Measured results (synthetic data — see limitations)

| Metric | Hybrid v1.0 | Keyword baseline |
|---|---|---|
| NDCG@5 | **1.000** | 1.000 |
| NDCG@10 | **1.000** | 0.970 |
| Precision@5 | **1.000** | 1.000 |
| Precision@10 | **1.000** | 0.900 |
| Tests | **127 passed** (CI on every push/PR) | — |
| Match latency | p50 4.31 ms / p95 5.21 ms (local, 200 requests) | — |
| Career-tips latency | p50 4.11 ms / p95 5.02 ms | — |
| Fairness check | Sample A 0.75 / B 0.25 → impact ratio 0.3333, flagged for human review (four-fifths reference 0.80) | — |

## Honest limitations

- 100% synthetic data: 30 fictional candidates, 10 jobs, 120 golden
  pairs. NDCG 1.000 proves the ranker implements the labelling rubric;
  it does **not** prove real-world accuracy.
- The fairness pool (n=30) demonstrates the method; it is not a powered
  adverse-impact audit.
- Known weak slices: sparse fresh-graduate resumes, niche/unlisted
  skills, alias variants outside the taxonomy, non-standard careers.
- Out of scope: automated rejection, salary decisions, inferring
  sensitive attributes (the schema rejects them).

## Run it

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload   # http://127.0.0.1:8000
python -m pytest tests/         # 127 tests
python src/hybrid_match.py      # golden-set evaluation
```

I designed and built this project myself, using an AI assistant for
guidance on structure, debugging, and documentation — all code was
reviewed and tested by me before submission.
