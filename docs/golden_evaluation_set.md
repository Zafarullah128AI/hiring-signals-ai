# Golden Evaluation Set — Design & Labelling Rubric

**Project:** Hiring Signals AI · **Internship:** Placement.pk Applied AI & ML
**Module / Task:** Week 2, Task 3 — Create a Test Set for Measuring Match Quality
**Author:** Zafarullah Shah · **Version:** `golden-v1.0.0`
**File:** `data/eval/golden_set.json` · **Generator:** `src/generate_golden_set.py` (seed 42)
**SHA-256:** `ee47fb5478e307ae9d4130ffeb5cffb99923bf6600a9c7370735abbb8a960fc6`
**Live prototype:** https://hiring-signals-ai.vercel.app · **Repo:** https://github.com/Zafarullah128AI/hiring-signals-ai

## Why a golden set

Ranking changes (weights, taxonomy, embeddings) are only improvements if they
measurably improve match quality. This frozen, hand-labelled set of **120
synthetic candidate–job pairs** is the yardstick: every model/taxonomy version
is scored against the same pairs, so NDCG/PR changes are attributable to the
change, not to shifting test data. All data is synthetic — no real people,
emails, or companies.

## Composition

4 role families × 30 pairs. Graded relevance labels 0–3 (not binary), because
matching is a ranking problem: a "good" candidate ranked above an "excellent"
one is a smaller error than an "irrelevant" one ranked first, and graded
labels let NDCG capture that.

| Role family | 3 excellent | 2 good | 1 weak | 0 irrelevant | Total |
|---|---:|---:|---:|---:|---:|
| AI/ML Engineer | 6 | 8 | 9 | 7 | 30 |
| Backend Python Developer | 6 | 8 | 9 | 7 | 30 |
| Frontend React Developer | 6 | 8 | 9 | 7 | 30 |
| Data Analyst | 6 | 8 | 9 | 7 | 30 |
| **Total** | **24** | **32** | **36** | **28** | **120** |

Relevant (label ≥ 2) = 56/120 (46.7%) — deliberately far denser than the real
~3% hire rate so ranking metrics have signal in a small set; PR-AUC is
reported with this base rate stated, never compared naively to production.

Each pair records: candidate skills (canonical, taxonomy `skills-v1.1.0`),
years, education; job title, seniority, required/mandatory/preferred skills;
matched/missing required skills; coverage; the boundary rule applied; slice
tags; and a one-line rationale. A label without a rationale is not accepted.

## Labelling rubric (boundary rules)

Apply in order; caps override coverage.

| Rule | Label | Condition |
|---|---|---|
| **R3** | 3 excellent | ≥90% required coverage, **all** mandatory skills, experience inside the seniority band |
| **R2** | 2 good | 60–89% required incl. all mandatory, experience close to band (≤1 yr below) |
| **R1** | 1 weak | 30–59% required, **or** any mandatory skill missing |
| **R0** | 0 irrelevant | <30% required, wrong role family |
| **HN cap** | ≤1 | Hard negative: superficial keyword overlap, substance mismatch (Java≠JavaScript, Excel reporting≠ML, Vue≠React) |
| **SP cap** | ≤2 | Sparse profile (≤2 skills): insufficient evidence for "excellent" |
| **SG cap** | ≤1 / ≤2 | Seniority guardrail: fresh graduate vs Senior role ≤1; 8+ yrs vs Intern role ≤2 (overqualification) |
| **FG rule** | — | Fresh graduates (0–1 yrs) on Intern/Junior roles judged on skills/projects, not years — they can earn 2–3 |

Tie-breakers: mandatory beats preferred (preferred overlap never rescues a
missing mandatory); coverage is computed on canonical skills only (aliases
normalised first, Module 2 Task 2); education/location never change a label
(proxy-exclusion, Week 1 RFC).

**Worked boundaries:** 4/5 required + mandatory met = 2, not 3. 5/5 required
but 0 yrs vs Senior = 1 (SG cap). 2 skills both mandatory for an Intern role
= 2 (SP cap), never 3. Java+SQL+Git vs React role = 0 (HN), despite "Java"
keyword overlap.

## Slices (failure-mode coverage)

| Slice | Pairs | What it catches |
|---|---:|---|
| `hard_negative` | 12 | Keyword traps: Java/JavaScript, Go/Google-style, adjacent stacks (PHP/Laravel, Vue), theory-only ML |
| `sparse_profile` | 12 | 1–2 skill profiles; model must not over-rank thin evidence |
| `fresh_graduate` | 24 | 0–1 yrs; must not be auto-rejected on Intern/Junior, must not top Senior lists |
| `seniority_guardrail` | 16 | 8 fresh-vs-Senior (≤1), 8 overqualified-vs-Intern (≤2) |
| `alias_variant` | 8 | Raw aliases (JS/py/ML/sklearn) stored canonical; tests normaliser+matcher together |
| `missing_mandatory` | 4 | Preferred-skill overlap must not hide missing mandatory skills |

Metrics are reported overall **and per slice**; a model that gains overall
NDCG by ranking hard negatives higher is rejected.

## Labelling process & agreement target

1. Pairs generated deterministically (seed 42) from family skill templates.
2. Each pair labelled by the rubric above; rationale + rule recorded per pair.
3. **Independent second pass:** re-label a blind 30-pair sample (25%, stratified
   by family/label) without seeing first labels; target **≥85% exact
   agreement** and ≥95% within-one-label agreement; report Cohen's κ
   (target ≥0.75) alongside raw agreement.
4. Disagreements are adjudicated against the written boundary rules; if a rule
   is ambiguous, the rule is clarified and version bumped — labels are never
   silently flipped to fit a model.
5. Any pair both passes find genuinely ambiguous is kept but tagged; ambiguous
   pairs are excluded from headline metrics and reported separately.

## Metrics

- **NDCG@5 / NDCG@10** (graded gains 0–3): primary shortlist-quality metric.
- **Precision@5 / Precision@10** (relevant = label ≥2) and **PR-AUC**
  (base rate 46.7% stated with every report).
- **Recall@20** of label-3 candidates (Stage-1 retrieval check).
- **Slice metrics:** hard-negative mean rank (must stay low), fresh-graduate
  NDCG on Intern/Junior, seniority-guardrail violation rate (label≤1 pairs in
  top 5 must be 0).
- Raw accuracy is **not** reported: with imbalanced relevance it rewards
  predicting "no hire" for everyone (Week 1 quiz lesson).

## Governance: versioning, hashing, anti-leakage

- **Frozen + hashed:** SHA-256 above; tests fail if the file changes without
  the docs hash being updated. Any label/pair change = new version
  (`golden-v1.1.0`…), changelog entry, old version retained for comparison.
- **Anti-leakage:** golden pairs are evaluation-only — never used for training,
  weight tuning, taxonomy alias mining, or prompt examples. Tuning uses
  separate development pairs; if a golden pair leaks into tuning, it is
  retired and replaced in the next version.
- **Chronological honesty:** synthetic pairs carry no dates, so no temporal
  split is claimed; when real application data arrives, evaluation splits by
  application date (Week 1 RFC) and the golden set becomes a regression suite.
- **Deterministic regeneration:** `python src/generate_golden_set.py`
  reproduces the file byte-identically (seed 42); CI test verifies this.
- **Fairness:** no name/gender/age/location features in pairs; education is
  recorded for slice analysis only and must not influence ranking.

## Tests

`tests/test_golden_set.py` (14 tests): exactly 120 pairs, unique IDs,
30/family, label distribution per family, canonical skills only, coverage
consistency, boundary invariants (label 3 ⇒ ≥90% + mandatory; hard negatives
≤1; sparse ≤2), seniority-guardrail cases, fresh-graduate presence, no PII,
SHA-256 matches this document, deterministic regeneration.

---

*I designed and built this myself, using an AI assistant for guidance on
structure, debugging, and documentation — all code was reviewed and tested by
me before submission.*
