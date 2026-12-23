# Model Card — Hiring Signals AI Matcher

**This is a human-in-the-loop decision-support tool. It ranks and
explains; a human recruiter decides. It must never be used for
automated hiring rejection without human review.**

- **Version:** hybrid-v1.0 (taxonomy skills-v1.1.0, 71 canonical skills)
- **Architecture:** deterministic hybrid scorer — 0.50 keyword skill
  coverage + 0.30 TF-IDF semantic similarity + 0.20 seniority fit,
  with mandatory-skill caps (all mandatory missing → 29, one missing
  → 49, <30% exact coverage → 39, seniority-gap caps 59/79) and a
  per-signal explainable breakdown that sums to the score. No trained
  ML model and no LLM in the scoring path; optional LLM only for
  career tips, behind guardrails with template fallback.
- **Training-data provenance:** 100% synthetic. 30 fictional
  candidates / 10 jobs generated with seed 42; 120-pair golden
  evaluation set, also synthetic. No real candidate data was used.
- **Intended use:** decision-support ranking and skill-gap guidance
  for a human recruiter; candidate-facing career tips.
- **Out of scope:** automated rejection, salary decisions, inferring
  sensitive attributes (schema rejects them), ranking real applicants
  at scale without a powered fairness audit. Hiring AI is high-risk
  under the EU AI Act and EEOC adverse-impact scrutiny — treat every
  output as auditable advice, not a decision.

## Offline performance & fairness (measured)

- Golden set (120 synthetic pairs): NDCG@5 1.000, NDCG@10 1.000,
  Precision@5/@10 1.000 vs keyword baseline NDCG@10 0.970 — synthetic
  and therefore optimistic; real-world performance is unproven.
- Fairness audit (Module 4): selection rates by group with
  adverse-impact ratio vs the four-fifths 0.80 reference; sample
  A 0.75 / B 0.25 → ratio 0.3333, flagged for human review. Pool
  audit n=30 synthetic — method demonstration, not a powered audit.
- Latency: match p50 4.31 ms / p95 5.21 ms (local, 200 requests).
- Known failure slices: sparse fresh-grad resumes (few skills →
  low coverage caps), niche/unlisted skills (taxonomy gaps),
  alias variants not in taxonomy, seniority bands for non-standard
  careers. Java/JavaScript/Python are deliberately never conflated.

## Drift & alerting thresholds

1. `unknown_skill_rate > 15%` of submitted skills not in taxonomy
   over 7 days → taxonomy review.
2. Score-distribution PSI > 0.20 vs baseline month → investigate
   input drift before trusting rankings.
3. `p95_latency > 200 ms` or LLM fallback rate > 25% over 1 hour →
   provider/routing incident (see RUNBOOK.md).
Also watch: adverse-impact ratio crossing below 0.80 on any audited
group, and guardrail block-rate spikes (attack or data change).
