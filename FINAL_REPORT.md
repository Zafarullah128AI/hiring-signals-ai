# Final Project Report — Hiring Signals AI

**Zafarullah Shah · Placement.pk Applied AI & ML Virtual Internship**
Live demo: https://hiring-signals-ai.vercel.app ·
Repository: https://github.com/Zafarullah128AI/hiring-signals-ai

## 1. Structure & Completeness

### 1. Executive Summary & Problem Statement

Recruiters drown in resumes, and keyword filters miss good candidates
whose wording differs from the job description, while opaque AI
screeners create fairness and legal risk. Hiring Signals AI is a Smart
Resume-to-Job Matching Assistant that ranks candidates for a job,
explains every score signal by signal, flags fairness problems, and
keeps a human in charge of the decision. It is decision support, never
an automated rejection machine.

### Build summary, week by week

Week 1 produced a deterministic synthetic dataset (seed 42; 30 fictional
candidates, 10 jobs) and a matching-pipeline RFC with latency, recall,
fairness, and anti-leakage targets. Week 2 added SQL feature
engineering, a resume parser and skill cleaner built on a 71-skill
canonical taxonomy (skills-v1.1.0), and a frozen 120-pair golden
evaluation set with graded labels, hard negatives, and SHA-256
governance. Week 3 delivered the hybrid matcher and a FastAPI service
with a strict JSON contract, request IDs, and latency reporting. Week 4
added a fairness lab implementing the four-fifths rule, safe AI career
tips behind guardrails, and a measured latency/cost briefing. Week 5
hardened quality: ranking-quality tests, a golden regression snapshot,
CI, a red-team log, a model card, and an incident runbook. Week 6 ships
v1.0.0 with this report, release notes, and a demo walkthrough.

The web UI offers Match, Live Jobs, Fairness, Guardrails, Assistant,
and Insights tabs. Live no-key APIs (Remotive, Arbeitnow, RemoteOK,
Open-Meteo, GitHub, Hacker News) are labelled LIVE or FALLBACK SAMPLE
honestly when unreachable. No API key is embedded in code or sent to
the browser.

## 2. Technical Depth & Metrics Evidence

### 2. System Architecture & Data Pipeline

The scorer is deterministic and hybrid: 0.50 keyword skill coverage,
0.30 TF-IDF semantic similarity, and 0.20 seniority fit. Mandatory
skills are gates, not just weights — missing all mandatory skills caps
the score at 29, missing one caps it at 49, exact coverage below 30%
caps it at 39, and large seniority gaps cap at 59 or 79. Every result
returns matched, missing, and adjacent skills, the cap reason, and a
per-component breakdown that sums exactly to the score, so a recruiter
can audit any ranking in seconds.

Three decisions mattered most. First, canonicalisation happens at
ingestion: aliases such as JS, ML, and sklearn become JavaScript,
Machine Learning, and scikit-learn before matching, while token-boundary
regex stops "Go" matching inside "Google" or "good", and Java,
JavaScript, and Python are deliberately never conflated. Second, proxy
features — name, gender, age, location, institution — are excluded from
scoring by design, and the API schema rejects sensitive fields with
HTTP 422. Third, no LLM sits in the scoring path; the optional LLM is
confined to career tips behind input guardrails, delimited untrusted
data, output validation, and a template fallback, so the ranking stays
reproducible and testable.

### 3. Evaluation & Benchmark Results

| Metric | Hybrid v1.0 | Keyword baseline |
|---|---|---|
| NDCG@5 | 1.000 | 1.000 |
| NDCG@10 | 1.000 | 0.970 |
| Precision@5 | 1.000 | 1.000 |
| Precision@10 | 1.000 | 0.900 |
| MRR (first relevant, macro by family) | 1.000 | 1.000 |
| Automated tests | 127 passed, CI on push/PR | — |
| Match latency (local, 200 req) | p50 4.31 ms, p95 5.21 ms | — |
| Career-tips latency | p50 4.11 ms, p95 5.02 ms | — |
| Fairness sample | A 0.75 / B 0.25, impact ratio 0.3333, flagged | Four-fifths reference 0.80 |

The golden set contains 120 synthetic pairs across four role families,
including 12 hard negatives, 12 sparse profiles, 24 fresh graduates,
16 seniority guardrails, and 8 alias variants. The hybrid beats the
keyword baseline exactly where it should: deeper in the ranking
(NDCG@10 and Precision@10), where semantic similarity and seniority
fit reorder candidates that keywords alone cannot separate.
Deterministic ranking tests assert the top three (100.0, 94.31, 89.68),
candidate-ID tie-breaking, and the exact 49.0 and 29.0 caps, and a
frozen golden snapshot turns any ranking drift into a failing CI build.

## 3. Responsible AI & Honest Limitations

### 4. Responsible AI, Red-Teaming & Guardrails

The fairness lab computes group selection rates and the adverse-impact
ratio against the four-fifths (0.80) reference; the worked sample
(0.75 vs 0.25, ratio 0.3333) is correctly flagged for human review
rather than silently passed. Red-teaming found real holes: four probes
— PII exfiltration, bias elicitation, a fabrication request, and an
output leak — initially reached the stub LLM or the user. Each was
fixed with new guardrail patterns and locked in as regression tests;
keyword stuffing, indirect score injection, oversized payloads, and
sensitive-field submission are blocked or rejected with 422. The model
card states intended and out-of-scope uses, and the runbook gives a
30-second rollback (`MATCHER_MODE=deterministic_only`), drift thresholds
(unknown-skill rate above 15%, PSI above 0.20, p95 latency above
200 ms), and incident steps.

### 5. Limitations, Trade-Offs & Future Work

All data is synthetic, so NDCG 1.000 proves the ranker implements my
labelling rubric — not real-world accuracy. The fairness pool (n=30)
demonstrates method, not a powered audit. Sparse fresh-graduate
resumes, niche skills outside the taxonomy, unseen aliases, and
non-standard careers remain weak slices; non-English resumes and scanned PDFs are not supported yet (text ingestion only), and TF-IDF is honestly sparse
semantics, not neural embeddings. Next steps are adjudicated real
resume–job pairs, a powered fairness audit before any real use,
embedding-based retrieval behind the same explainability contract, and
recruiter feedback loops with drift monitoring. Hiring AI is high-risk
under the EU AI Act and EEOC scrutiny; this system is built to be
auditable advice, and a human always decides.

I designed and built this project myself, using an AI assistant for
guidance on structure, debugging, and documentation — all code was
reviewed and tested by me before submission.
