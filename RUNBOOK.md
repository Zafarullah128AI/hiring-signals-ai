# Runbook — Incident & Rollback (Hiring Signals AI)

## 30-second emergency rollback

1. Set environment variable **`MATCHER_MODE=deterministic_only`** in
   the Vercel project settings and redeploy (or promote the previous
   deployment). This disables ML/LLM layers: career tips serve
   template advice only, guardrails stay on, and basic deterministic
   skill matching stays online.
2. Verify: `GET /healthz` returns 200 with expected model_version;
   `POST /api/v1/match` scores the smoke candidate; `POST
   /api/v1/career-tips` returns `source: "template"`.
3. Announce in the team channel: time, trigger, mode, owner.

## Version rollback

- Promote the last known-good Vercel deployment (Deployments →
  previous build → Promote), or revert the GitHub commit on `main`
  and let auto-deploy rebuild. Cache keys contain model_version +
  taxonomy_version, so stale scores cannot survive a rollback.
- After rollback, re-run the golden ranking snapshot
  (`tests/test_ranking_quality.py`) and the fairness audit before
  re-enabling the LLM layer.

## Incident triggers

- p95 latency > 200 ms or fallback rate > 25% (1h): check provider
  status; circuit-break to deterministic_only if it persists.
- unknown_skill_rate > 15% (7d): taxonomy drift — review unlisted
  skills, extend taxonomy, bump taxonomy_version.
- Score PSI > 0.20: freeze ranking changes, compare input mix vs
  baseline, re-run golden set + fairness audit.
- Adverse-impact ratio < 0.80 on an audited group: pause automated
  use of rankings for that pool, human review of caps/thresholds,
  document findings before resuming.
- Guardrail block-rate spike: possible injection campaign — keep
  guardrails on, inspect flag types (never raw PII), tighten
  patterns with regression tests.

## Verification checklist after any rollback

Health 200 · match smoke score unchanged · tips source=template ·
127-test suite green in CI · fairness ratio recomputed · incident
note written (what, when, impact, fix, follow-up).
