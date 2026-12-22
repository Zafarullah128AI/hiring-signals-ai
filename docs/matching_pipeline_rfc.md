# Engineering RFC: Design the Matching Pipeline & Skill List

**Project:** Hiring Signals AI  
**Internship:** Placement.pk — Applied AI & Machine Learning Internship  
**Week / Task:** Week 1, Task 2 — Design the Matching Pipeline & Skill List  
**Author:** Zafarullah Shah  
**Status:** Design proposal for implementation in the capstone  
**Live prototype:** https://hiring-signals-ai.vercel.app  
**Repository:** https://github.com/Zafarullah128AI/hiring-signals-ai

## Summary

This RFC designs a candidate-to-job matching pipeline that scales from the Week 1
sample dataset (30 candidates, 10 jobs) to a production-sized pool of **50,000
candidates and 5,000 jobs**, while staying fast (p95 end-to-end latency under
**150 ms**), explainable (every score ships with a human-readable breakdown), and
fair (no proxy features, audited selection rates). The design uses a two-stage
retrieval-and-reranking architecture, a canonical skill taxonomy applied at
ingestion time, a strict JSON API contract, and anti-leakage / fairness safeguards
with a deterministic fallback so the system never fails with an opaque error.

---

## 1. Two-Stage Architecture

Matching 50,000 candidates against 5,000 jobs naively means 250 million pair
scores per full run — far too slow for an interactive API. The pipeline therefore
splits into a cheap, high-recall **retrieval stage** and a precise, explainable
**reranking stage**.

### Stage 1 — Candidate retrieval (top 100, < 25 ms)

- **Inverted index on canonical skills.** Each canonical skill maps to a posting
  list of candidate IDs (and job IDs) that have it. For a job with 5 required
  skills, unioning the posting lists typically touches only a few thousand
  candidates instead of all 50,000.
- **Sparse vector similarity.** Candidates and jobs are also represented as
  TF-IDF vectors over canonical skills (honestly labelled as sparse TF-IDF
  vectors, not neural embeddings). Cosine similarity against the inverted-index
  shortlist produces a fast approximate ranking.
- **Output:** the **top 100** candidates per job (or top 100 jobs per candidate),
  retrieved in **under 25 ms** at p95. Recall target: ≥ 98% of the true top-20
  (measured offline against brute-force scoring) must appear in the top 100.

### Stage 2 — Explainable reranker (0–100 score)

Each of the 100 retrieved pairs gets a transparent, additive score out of 100:

| Component | Max points | How it is computed |
|---|---:|---|
| Required-skill coverage | 55 | `55 × (matched required skills / total required skills)` |
| Nice-to-have skill bonus | 10 | `10 × (matched preferred skills / total preferred skills)` |
| Experience fit | 20 | Full points inside the target band; decays with the experience delta (see below) |
| Education fit | 10 | Meets/exceeds required level = 10; one level below = 5; otherwise 0 |
| Location / remote fit | 5 | Same city or remote-compatible = 5; relocatable = 2; otherwise 0 |
| **Total** | **100** | Sum of components, then penalties and caps applied |

**Experience delta.** If a job targets 3 years and the candidate has 3–5 years,
full 20 points. Each year below target loses 4 points (floor 0); each year above
target + 2 loses 1 point (over-qualification is a mild signal, not a rejection).

**Mandatory-skill penalty and cap.** Required skills are not all equal: a job may
flag 1–3 skills as *mandatory* (must-have). Missing a mandatory skill subtracts
**8 points per missing mandatory skill**. If a candidate is missing **50% or more
of the required skills**, the final score is **capped at 40** regardless of other
components — a candidate who cannot do half the job should never rank as a strong
match because of location or education points. The cap and penalty are always
reported in the score breakdown, never applied silently.

**Worked example.** Job requires Python, FastAPI, SQL, Docker (mandatory: Python,
FastAPI), prefers AWS. Candidate has Python, FastAPI, SQL, 4 years experience
(target 3), BS (required BS), remote. Score = coverage 55×3/4 = 41.25, preferred
0, experience 20, education 10, location 5 → **76.25**, no mandatory penalty, no cap.

### Latency budget (p95 < 150 ms end-to-end)

| Step | Budget |
|---|---:|
| Request validation + guardrails (injection/PII check) | 5 ms |
| Stage 1 retrieval (inverted index + TF-IDF cosine, top 100) | 25 ms |
| Stage 2 reranking (100 pairs × additive scoring) | 40 ms |
| Explanation generation (breakdown + upskilling tip) | 20 ms |
| Fairness logging (async, off critical path) | 0 ms (queued) |
| Serialization + network overhead | 30 ms |
| Safety margin | 30 ms |
| **Total p95 budget** | **150 ms** |

### Cold start and empty profiles

- **New candidate, few skills:** score what exists; missing fields contribute 0
  for that component but never crash scoring. The response flags
  `profile_completeness` (e.g. 0.4) so the UI can prompt the user to add skills.
- **Empty profile (no skills at all):** return HTTP 200 with an empty match list
  and a clear message — *"Add at least one skill to see matches"* — plus popular
  skills to pick from. Never return a 500 or a meaningless ranking.
- **New job, no applicants yet:** Stage 1 still retrieves from the full candidate
  pool; cold start is a data problem, not a code path problem.
- **Unknown skill strings:** canonicalization (Section 2) maps known aliases;
  truly unknown skills are kept as-is, indexed, and logged for taxonomy review
  rather than dropped.

---

## 2. Canonical Skill Taxonomy

Skill strings are messy: "JS", "JavaScript", and "java script" are the same skill.
Matching on raw strings silently loses matches. The fix is a **canonical skill
taxonomy**: every skill has one canonical name and a list of aliases, and
**canonicalization happens at ingestion time** — when a candidate profile or job
posting is saved, its skills are rewritten to canonical form before indexing.
Query-time matching then compares canonical forms only, which keeps Stage 1 fast
and makes coverage math exact.

### Alias mappings (12+ examples)

| Canonical skill | Aliases mapped to it |
|---|---|
| JavaScript | JS, java script, ECMAScript, ES6 |
| TypeScript | TS |
| Python | py, python3 |
| Machine Learning | ML, machine-learning |
| Deep Learning | DL |
| Natural Language Processing | NLP |
| scikit-learn | sklearn, scikit learn |
| FastAPI | fast-api, fast api |
| PostgreSQL | postgres, psql |
| Amazon Web Services | AWS |
| Google Cloud Platform | GCP, google cloud |
| Microsoft Azure | azure |
| React | reactjs, react.js |
| Node.js | node, nodejs |
| REST APIs | REST, RESTful APIs, rest api |
| Git | git vcs |
| SQL | structured query language |
| Data Analysis | data analytics |

Canonicalization rules: lowercase, trim, collapse internal whitespace/hyphens,
then alias-table lookup; if no alias matches, title-case the cleaned string and
keep it as a provisional canonical skill pending review. The taxonomy is versioned
(`taxonomy_version` in every API response) so score changes after a taxonomy
update are explainable.

### Mandatory vs nice-to-have weighting

Job postings separate skills into three tiers, weighted differently in Stage 2:

| Tier | Meaning | Scoring treatment |
|---|---|---|
| Mandatory | Cannot do the job without it (1–3 per job) | Counts in coverage; −8 points each if missing |
| Required | Expected for the role | Counts in coverage (55-point component) |
| Nice-to-have | Preferred, not expected | Bonus only (10-point component), never penalised |

This prevents a common failure: a candidate matching many nice-to-have skills
outranking a candidate who matches all mandatory skills. Coverage of mandatory +
required skills dominates the score by design (55 + penalties vs 10 bonus).

---

## 3. Explainable API JSON Contract

Every match response explains itself. A recruiter or candidate must be able to see
*why* a score is what it is without reading code.

**Request:** `POST /api/match`

```json
{
  "skills": ["Python", "FastAPI", "SQL"],
  "years_experience": 4,
  "education": "BS",
  "location": "Remote",
  "top_k": 5
}
```

**Response (one match shown):**

```json
{
  "model_version": "matching-v1.0.0",
  "taxonomy_version": "skills-v1.0.0",
  "profile_completeness": 1.0,
  "matches": [
    {
      "job_id": 7,
      "job_title": "Python Developer",
      "score": 76.25,
      "matched_required": ["Python", "FastAPI", "SQL"],
      "missing_required": ["Docker"],
      "matched_preferred": [],
      "missing_preferred": ["Amazon Web Services"],
      "score_breakdown": {
        "required_skill_coverage": 41.25,
        "preferred_skill_bonus": 0.0,
        "experience_fit": 20.0,
        "education_fit": 10.0,
        "location_fit": 5.0,
        "mandatory_penalty": 0.0,
        "cap_applied": null,
        "total": 76.25
      },
      "upskilling_tip": "Learning Docker would raise your score for this role from 76 to about 90 and unlock 3 more matching jobs."
    }
  ]
}
```

Contract guarantees:

- `score_breakdown` components always sum to `score` (after penalty/cap, which are
  explicit fields, never hidden adjustments).
- `matched_required` / `missing_required` use canonical skill names.
- `model_version` and `taxonomy_version` are present in every response so any
  historical score can be reproduced and audited.
- `upskilling_tip` names the single missing skill with the highest score gain —
  turning a rejection into an actionable next step.
- Errors return structured JSON (`{"error": {"code": "...", "message": "..."}}`)
  with a correct HTTP status — never a stack trace or opaque 500.

---

## 4. Anti-Leakage, Fairness, and Fallback

### Anti-leakage: chronological split

When evaluating or tuning the matcher on historical hiring data, training/tuning
data must come **before** test data in time. A random split leaks future
information (e.g. a skill that only became popular later, or the same candidate
appearing in both sets) and inflates metrics. Rule: **split by date** — tune on
applications from months 1–4, evaluate on months 5–6, and never let a candidate's
later application influence scoring of their earlier one. Features must only use
information available at application time.

### Proxy exclusion and fairness

- **Excluded features:** name, gender, age, photo, and any direct demographic
  attribute are never scoring inputs. Location is used only as a remote/relocation
  fit signal (5 points), never as a quality signal.
- **Proxy awareness:** education institution name, graduation year (age proxy),
  and address granularity (neighbourhood-level) are excluded because they can
  proxy for protected characteristics. Education *level* (BS/MS/PhD) is kept
  because it is a stated job requirement.
- **Fairness audit:** for each job, score the full candidate pool and compute
  mean score and top-quartile selection rate by group (e.g. location, education
  level). The **fairness ratio** = lowest group selection rate ÷ highest group
  selection rate; the four-fifths rule flags ratios below **0.80** for review.
  Audits run on every model/taxonomy version change, with the small-sample caveat
  stated when group sizes are tiny (as in the 30-candidate sample dataset).

### Evaluation metrics

| Metric | Target | What it measures |
|---|---:|---|
| Precision@5 | ≥ 0.80 | Of the top 5 shown, how many are genuinely relevant |
| Precision@10 | ≥ 0.70 | Same, at rank 10 |
| NDCG@10 | ≥ 0.85 | Ranking quality — best matches ranked highest |
| Stage 1 recall@100 | ≥ 0.98 | Retrieval keeps the true top matches |
| Fairness ratio | ≥ 0.80 | Four-fifths rule across audited groups |
| p95 latency | < 150 ms | End-to-end API response time |
| Explanation coverage | 100% | Every score ships a breakdown that sums correctly |

### Deterministic fallback — never an opaque 500

If the TF-IDF index, a live API, or any ML component fails, the system degrades to
a **deterministic weighted skill-overlap scorer**: canonical-skill set overlap with
the same 0–100 component weights, computed with plain set operations and no
external dependencies. The response is labelled `"mode": "fallback"` with the same
JSON contract, so clients never break. The same input always produces the same
output (fixed seed 42 for any synthetic data, sorted tie-breaking by ID), making
every score reproducible. Guardrails run before scoring: prompt-injection patterns
in resume text are blocked, emails/phone numbers are redacted, and oversized
inputs are rejected with a clear 400 — the API fails *loudly and clearly* on bad
input, and *gracefully* on internal failure, but never with an opaque 500.

---

## Conclusion

The pipeline is deliberately boring where it should be (set overlap, additive
scores, canonical strings) and careful where it matters (explanations, fairness
audits, leakage-free evaluation, deterministic fallback). It already runs in
prototype form in Hiring Signals AI — hybrid ranking, per-signal score breakdowns,
fairness audit, and guardrails — and this RFC is the blueprint for scaling that
prototype to 50,000 candidates and 5,000 jobs without losing explainability.

---

*I designed and built this myself, using an AI assistant for guidance on structure,
debugging, and documentation — all code was reviewed and tested by me before
submission.*
