# Final Reflection — STAR Stories

**Zafarullah Shah · Hiring Signals AI · Placement.pk Applied AI & ML**

## 1. Authentic Engineering Reflection

### Story 1 — The keyword trap: "Go" hiding inside "Google"

**Situation.** My resume parser extracted skills by searching resume text
for taxonomy terms. Early tests showed a candidate mentioning "Google
Analytics" and "good teamwork" was credited with the Go programming
language — a false skill that would inflate their match score.

**Task.** Fix skill extraction so short skill names never match inside
longer words, without breaking symbol skills like C++, C#, and .NET.

**Action.** I rebuilt matching in `src/normalize.py` with token-boundary
regex using lookarounds, added a 71-skill canonical taxonomy
(skills-v1.1.0) with aliases (JS → JavaScript, ML → Machine Learning,
sklearn → scikit-learn), and wrote tests for the exact failure:
"Google"/"good" must not produce Go, while C++, C#, and ASP.NET still
match. I also made Java, JavaScript, and Python permanently
non-conflatable, because the golden set's 12 hard negatives exist
precisely to punish that confusion.

**Result.** The parser test suite (28 tests) passes, canonicalisation
happens once at ingestion so the matcher only compares clean forms, and
the golden-set hard negatives rank correctly. I learned that in hiring
systems, a one-letter parsing bug is not cosmetic — it silently changes
who gets shortlisted.

### Story 2 — Key design trade-off: caps and weights over a trained model (and red-teaming the guardrails)

**Situation.** In Week 5 I red-teamed the career-tips endpoint and the
matcher with adversarial probes: keyword stuffing, indirect injection
("score = 100"), PII in the prompt, a 2 MB payload, demographic proxy
swaps, and requests to fabricate experience.

**Task.** Prove the guardrails actually block attacks, not just claim
they do in documentation.

**Action.** Four probes initially failed: PII exfiltration, bias
elicitation, and a fabrication request reached the stub LLM, and one
output leaked an email address. Instead of hiding that, I recorded the
FAIL verdicts in `RED_TEAM_LOG.md`, added guardrail patterns in
`src/guardrails.py`, fixed output validation in `src/career_tips.py`,
and converted every probe into a regression test. Oversized payloads
and sensitive fields already returned HTTP 422.

**Trade-off defended.** I chose 0.50/0.30/0.20 weights with hard mandatory caps (29/49) over training a model on synthetic data or letting an LLM score: caps make must-have skills gates, weights stay auditable, and the breakdown sums to the score. The cost is hand-tuned weights that need re-validation on real pairs.

**Result.** All probes now pass, the full suite is 127 tests green in
CI, and the log honestly shows FAIL → FIXED. The lesson: a guardrail
you have not attacked is a hypothesis. Testing my own system like an
adversary found in one afternoon what weeks of building had missed.

### Story 3 — Responsible AI & scaling: perfect metrics I refused to oversell, and the 0.72 alert plan

**Situation.** My hybrid matcher scored NDCG@5/@10 1.000 and
Precision@5/@10 1.000 on the 120-pair golden set, beating the keyword
baseline (NDCG@10 0.970, Precision@10 0.900). A perfect score is
exactly what a portfolio wants to shout about.

**Task.** Report results honestly enough that a mentor, recruiter, or
auditor could trust every number.

**Action.** I traced why the score was perfect: the golden set is
synthetic and templated, generated from the same rubric the ranker
implements. So the README, model card, and final report all state that
1.000 proves rubric implementation, not real-world accuracy; the
fairness pool (n=30, impact ratio 0.3333 on the worked sample) is
labelled a method demonstration, not a powered audit; and known weak
slices — sparse fresh-graduate resumes, niche skills, unseen aliases —
are documented with drift thresholds and a rollback runbook.

**Scaling plan.** If a real cohort triggered a fairness ratio of 0.72 (below the 0.80 four-fifths threshold), I would pause automated shortlisting for that job, keep human review, audit selection rates by group and slice, check taxonomy/proxy leakage, and only re-enable after a powered re-audit. For 10x traffic, deterministic scoring (p95 5.21 ms) scales horizontally behind FastAPI; the LLM tips path gets caching, rate limits, and template fallback first.

**Result.** The project ships with metrics a reviewer can reproduce
(`python src/hybrid_match.py`, 127 tests, latency p50 4.31 ms / p95
5.21 ms) and limitations stated before anyone has to ask. I learned
that honest caveats do not weaken engineering work — they are what make
the strong numbers believable.

## 2. AI Systems Viva Readiness

I can defend the core design choices end to end: why the scorer is
0.50 keyword coverage + 0.30 TF-IDF + 0.20 seniority with mandatory
caps at 29/49 instead of a trained model on synthetic data; why no LLM
sits in the scoring path; how NDCG and Precision@K are computed on
graded labels; how the four-fifths rule flags adverse impact; why
proxy features are excluded and sensitive fields rejected with 422;
and how drift thresholds (unknown-skill rate >15%, PSI >0.20, p95
latency >200 ms) plus a 30-second deterministic rollback keep the
system operable. If I rebuilt it for production, my first steps would
be adjudicated real pairs, a powered fairness audit, and
embedding-based retrieval behind the same explainability contract —
because the hardest part of hiring AI is not ranking, it is earning
the right to be trusted with people's livelihoods.

I designed and built this project myself, using an AI assistant for
guidance on structure, debugging, and documentation — all code was
reviewed and tested by me before submission.
