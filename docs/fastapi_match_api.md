# FastAPI Matching API — Module 3 Task 3

The Module 3 Task 1 hybrid matcher (`src/hybrid_match.py`) exposed as a
production-shaped HTTP service in `src/api.py`. The same router is mounted
into the showcase app (`app/main.py`), so the live Vercel deployment serves
it too: <https://hiring-signals-ai.vercel.app/healthz>

## Run locally

```bash
pip install -r requirements.txt
uvicorn src.api:app --reload        # standalone service
# or: uvicorn app.main:app --reload # full showcase app incl. this API
```

Interactive Swagger UI: <http://127.0.0.1:8000/docs> ·
OpenAPI JSON: <http://127.0.0.1:8000/openapi.json>

## Endpoints

### `GET /healthz`

Liveness + loaded-model metadata. Resources (taxonomy, weights) are loaded
**once** in the FastAPI lifespan handler into `app.state` — never per
request (a lazy fallback covers serverless runtimes that skip lifespan).

```bash
curl http://127.0.0.1:8000/healthz
```

```json
{"status": "ok", "model_version": "hybrid-v1.0",
 "taxonomy_version": "skills-v1.1.0", "taxonomy_skills": 71,
 "weights": {"keyword": 0.5, "semantic_tfidf": 0.3, "seniority": 0.2},
 "resources_loaded": true}
```

### `POST /api/v1/match`

Explainable candidate–job score. Aliases are canonicalized server-side
(`py → Python`, `fast-api → FastAPI`); mandatory-skill caps from Task 1
apply unchanged.

```bash
curl -X POST http://127.0.0.1:8000/api/v1/match \
  -H "Content-Type: application/json" \
  -H "X-Request-ID: demo-1" \
  -d '{
    "candidate": {"skills": ["Python", "FastAPI", "SQL", "Pytest"],
                  "years_experience": 3},
    "job": {"title": "Backend Python Developer",
            "required_skills": ["Python", "FastAPI", "SQL", "Docker"],
            "mandatory_skills": ["Python", "FastAPI"],
            "preferred_skills": ["AWS"],
            "seniority": "Mid"}
  }'
```

Response (abridged — breakdown components sum exactly to `score`):

```json
{"score": 68.88,
 "matched_skills": ["Python", "FastAPI", "SQL"],
 "missing_skills": ["Docker"],
 "missing_mandatory": [],
 "adjacent_matches": [],
 "breakdown": {"keyword": 31.87, "semantic_tfidf": 17.01,
               "seniority": 20.0, "cap_adjustment": 0.0},
 "components": {"keyword": 0.6375, "semantic_tfidf": 0.5669, "seniority": 1.0},
 "cap_applied": null, "cap_reason": null, "seniority_fit": 1.0,
 "explanation": ["Matched 3/4 required skills: Python, FastAPI, SQL", "..."],
 "model_version": "hybrid-v1.0", "taxonomy_version": "skills-v1.1.0",
 "request_id": "demo-1", "latency_ms": 0.499}
```

`request_id` echoes the client's `X-Request-ID` header when sent, otherwise
a generated UUID hex — every score is traceable in logs.
`latency_ms` is server-side scoring time.

## Validation & limits (all rejected with **422** before scoring)

Pydantic v2 schemas (`extra="forbid"` — unknown fields such as `name`,
`education`, `location` are rejected, so proxy features cannot sneak in):

| Rule | Limit |
|---|---|
| Total skills (candidate + required + mandatory + preferred) | ≤ 100 |
| Request body size (`/api/v1/match`) | ≤ 50 KB (Content-Length **and** actual body checked) |
| Each skill string | 1–100 chars, non-blank after trim |
| `required_skills` | at least 1 |
| `years_experience` / `min_years_experience` | 0–60 |
| `seniority` | `Intern` \| `Junior` \| `Mid` \| `Senior` \| `Lead` |

Example 422 (101 skills):

```json
{"detail": [{"type": "value_error",
             "msg": "Value error, too many skills: 101 > 100 total allowed",
             "loc": ["body"]}]}
```

## Tests

`python tests/test_api.py` — 21 TestClient tests: health, full response
contract, alias canonicalization, mandatory cap over HTTP, request-id
echo, determinism, load-once proof, and 422s for missing fields, empty
required skills, unknown fields, wrong types, negative experience, invalid
seniority, blank skills, >100 skills, >50 KB body, malformed JSON — plus
OpenAPI/Swagger availability and the showcase-app mount (existing
`/api/health` route verified intact).

*I designed and built this myself, using an AI assistant for guidance on
structure, debugging, and documentation — all code was reviewed and tested
by me before submission.*
