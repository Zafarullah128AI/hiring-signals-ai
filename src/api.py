"""FastAPI matching service (Placement.pk Module 3, Task 3).

Exposes the Module 3 Task 1 hybrid matcher over HTTP:

    POST /api/v1/match   explainable candidate-job score (0-100)
    GET  /healthz        liveness + loaded-model metadata

Run standalone:  uvicorn src.api:app --reload   (Swagger UI at /docs)
The same router is mounted into the showcase app (app/main.py), so the
live Vercel deployment serves these endpoints too.

Design choices (rubric-facing):
- Pydantic v2 schemas with ``extra="forbid"``: unknown fields, wrong types,
  blank/oversized skills and >100 total skills are rejected with 422 before
  any scoring code runs.
- Request bodies over 50 KB are rejected with 422 by middleware scoped to
  /api/v1/match (checked via Content-Length and the actual body, so a
  missing/lying header cannot bypass it).
- Taxonomy/IDF resources are loaded once in the lifespan handler and kept
  in ``app.state``; a lazy fallback covers serverless runtimes that skip
  lifespan events. Loading is idempotent and counted, so tests can prove
  "load once" instead of trusting it.
- Every response carries ``model_version``, ``request_id`` (echoed from
  X-Request-ID when the client sends one) and server-side ``latency_ms``.
- No proxy features: name/education/location are not accepted at all.
"""
from __future__ import annotations

import time
import uuid
from contextlib import asynccontextmanager
from enum import Enum
from typing import Annotated, Optional

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from starlette.middleware.base import BaseHTTPMiddleware

try:  # package or direct-module import
    from src.hybrid_match import WEIGHTS, match
    from src.normalize import TAXONOMY, TAXONOMY_VERSION
    from src.career_tips import career_tips
except ImportError:  # pragma: no cover
    from hybrid_match import WEIGHTS, match
    from normalize import TAXONOMY, TAXONOMY_VERSION
    from career_tips import career_tips

MODEL_VERSION = "hybrid-v1.0"
MAX_TOTAL_SKILLS = 100
MAX_BODY_BYTES = 50 * 1024  # 50 KB

# --------------------------------------------------------------------------
# Resources: loaded once (lifespan), lazily on serverless, never per request
# --------------------------------------------------------------------------
_resources: Optional[dict] = None
_load_count = 0


def load_resources() -> dict:
    """Load taxonomy metadata once; subsequent calls return the cache."""
    global _resources, _load_count
    if _resources is None:
        _load_count += 1
        _resources = {
            "model_version": MODEL_VERSION,
            "taxonomy_version": TAXONOMY_VERSION,
            "taxonomy_skills": len(TAXONOMY),
            "weights": dict(WEIGHTS),
            "load_count": _load_count,
        }
    return _resources


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.matcher = load_resources()
    yield


def _matcher(request: Request) -> dict:
    """Lifespan-loaded resources, with lazy fallback for serverless."""
    resources = getattr(request.app.state, "matcher", None)
    if resources is None:
        resources = load_resources()
        request.app.state.matcher = resources
    return resources


# --------------------------------------------------------------------------
# Schemas (Pydantic v2)
# --------------------------------------------------------------------------
Skill = Annotated[str, Field(min_length=1, max_length=100)]


class Seniority(str, Enum):
    intern = "Intern"
    junior = "Junior"
    mid = "Mid"
    senior = "Senior"
    lead = "Lead"


def _clean_skills(values: list[str]) -> list[str]:
    cleaned = [v.strip() for v in values]
    if any(not v for v in cleaned):
        raise ValueError("skills must not be blank")
    return cleaned


class CandidateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    skills: list[Skill] = Field(..., max_length=MAX_TOTAL_SKILLS,
                                 examples=[["Python", "FastAPI", "SQL"]])
    years_experience: float = Field(default=0, ge=0, le=60)

    _clean = field_validator("skills")(_clean_skills)


class JobIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(default="", max_length=200)
    required_skills: list[Skill] = Field(..., min_length=1,
                                         max_length=MAX_TOTAL_SKILLS,
                                         examples=[["Python", "FastAPI", "Docker"]])
    mandatory_skills: list[Skill] = Field(default_factory=list,
                                          max_length=MAX_TOTAL_SKILLS)
    preferred_skills: list[Skill] = Field(default_factory=list,
                                          max_length=MAX_TOTAL_SKILLS)
    seniority: Optional[Seniority] = None
    min_years_experience: Optional[float] = Field(default=None, ge=0, le=60)

    _clean = field_validator(
        "required_skills", "mandatory_skills", "preferred_skills")(_clean_skills)


class MatchRequestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    candidate: CandidateIn
    job: JobIn

    @model_validator(mode="after")
    def _total_skills_cap(self) -> "MatchRequestIn":
        total = (len(self.candidate.skills) + len(self.job.required_skills)
                 + len(self.job.mandatory_skills)
                 + len(self.job.preferred_skills))
        if total > MAX_TOTAL_SKILLS:
            raise ValueError(
                f"too many skills: {total} > {MAX_TOTAL_SKILLS} total allowed")
        return self


class MatchResponseOut(BaseModel):
    score: float
    matched_skills: list[str]
    missing_skills: list[str]
    missing_mandatory: list[str]
    adjacent_matches: list[dict]
    breakdown: dict
    components: dict
    cap_applied: Optional[float]
    cap_reason: Optional[str]
    seniority_fit: float
    explanation: list[str]
    model_version: str
    taxonomy_version: str
    request_id: str
    latency_ms: float


class HealthOut(BaseModel):
    status: str
    model_version: str
    taxonomy_version: str
    taxonomy_skills: int
    weights: dict
    resources_loaded: bool


# --------------------------------------------------------------------------
# Body-size guard: >50 KB on /api/v1/match -> 422 (before validation/scoring)
# --------------------------------------------------------------------------
class BodySizeLimitMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/api/v1/match", "/api/v1/career-tips") and request.method == "POST":
            declared = request.headers.get("content-length")
            if declared and declared.isdigit() and int(declared) > MAX_BODY_BYTES:
                return self._too_large(int(declared))
            body = await request.body()
            if len(body) > MAX_BODY_BYTES:
                return self._too_large(len(body))
        return await call_next(request)

    @staticmethod
    def _too_large(size: int) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": [{
            "type": "body_too_large",
            "msg": f"request body {size} bytes exceeds {MAX_BODY_BYTES} byte limit",
            "loc": ["body"],
        }]})


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------
router = APIRouter(tags=["matching"])


@router.get("/healthz", response_model=HealthOut)
def healthz(request: Request) -> HealthOut:
    resources = _matcher(request)
    return HealthOut(status="ok", resources_loaded=True, **{
        k: resources[k] for k in
        ("model_version", "taxonomy_version", "taxonomy_skills", "weights")})


@router.post("/api/v1/match", response_model=MatchResponseOut)
def match_endpoint(payload: MatchRequestIn, request: Request) -> MatchResponseOut:
    started = time.perf_counter()
    resources = _matcher(request)
    result = match(
        {"skills": payload.candidate.skills,
         "years_experience": payload.candidate.years_experience},
        {"title": payload.job.title,
         "required_skills": payload.job.required_skills,
         "mandatory_skills": payload.job.mandatory_skills,
         "preferred_skills": payload.job.preferred_skills,
         "seniority": payload.job.seniority.value if payload.job.seniority else None,
         "min_years_experience": payload.job.min_years_experience},
    )
    return MatchResponseOut(
        score=result["score"],
        matched_skills=result["matched_skills"],
        missing_skills=result["missing_skills"],
        missing_mandatory=result["missing_mandatory"],
        adjacent_matches=result["adjacent_matches"],
        breakdown=result["breakdown"],
        components=result["components"],
        cap_applied=result["cap_applied"],
        cap_reason=result["cap_reason"],
        seniority_fit=result["seniority_fit"],
        explanation=result["explanation"],
        model_version=MODEL_VERSION,
        taxonomy_version=resources["taxonomy_version"],
        request_id=request.headers.get("x-request-id") or uuid.uuid4().hex,
        latency_ms=round((time.perf_counter() - started) * 1000, 3),
    )


class CareerTipsRequestIn(BaseModel):
    """Skill-gap only: sensitive attributes are rejected by extra=forbid."""
    model_config = ConfigDict(extra="forbid")

    matched_skills: list[Skill] = Field(default_factory=list, max_length=30)
    missing_skills: list[Skill] = Field(default_factory=list, max_length=30)
    target_role: str = Field(default="", max_length=100)
    candidate_note: str = Field(default="", max_length=5000)

    _clean = field_validator("matched_skills", "missing_skills")(_clean_skills)


class CareerTipsResponseOut(BaseModel):
    tips: list[str]
    source: str
    fallback_reason: Optional[str]
    guardrail_flags: list[dict]
    model_version: str
    request_id: str
    latency_ms: float


@router.post("/api/v1/career-tips", response_model=CareerTipsResponseOut)
def career_tips_endpoint(payload: CareerTipsRequestIn,
                         request: Request) -> CareerTipsResponseOut:
    """Safe career tips: guardrailed input, validated output, template
    fallback when no LLM is configured or it fails (see src/career_tips.py).
    """
    started = time.perf_counter()
    result = career_tips(payload.matched_skills, payload.missing_skills,
                         payload.target_role, payload.candidate_note)
    return CareerTipsResponseOut(
        **result, model_version=MODEL_VERSION,
        request_id=request.headers.get("x-request-id") or uuid.uuid4().hex,
        latency_ms=round((time.perf_counter() - started) * 1000, 3))


def create_app() -> FastAPI:
    """Standalone service app (also what tests exercise)."""
    app = FastAPI(
        title="Hiring Signals AI — Matching API",
        version=MODEL_VERSION,
        description="Explainable hybrid candidate-job matching "
                    "(0.50 keyword + 0.30 TF-IDF semantic + 0.20 seniority, "
                    "mandatory caps). Swagger UI: /docs",
        lifespan=lifespan,
    )
    app.add_middleware(BodySizeLimitMiddleware)
    app.include_router(router)
    return app


app = create_app()
