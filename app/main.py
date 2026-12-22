"""Hiring Signals AI - FastAPI showcase app.

Run:  uvicorn app.main:app --reload   (from repo root)
Then open http://127.0.0.1:8000
"""
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.api import BodySizeLimitMiddleware, lifespan as matcher_lifespan
from src.api import router as matcher_router
from src.fairness import fairness_audit
from src.features_sql import build_db, candidate_rows, feature_summary, job_rows
from src.guardrails import check_text
from src.matching import rank_jobs

app = FastAPI(title="Hiring Signals AI",
              description="Explainable hybrid candidate-job matching (Placement.pk Applied AI & ML internship showcase)",
              lifespan=matcher_lifespan)
# Module 3 Task 3: POST /api/v1/match + GET /healthz on the live app too.
app.add_middleware(BodySizeLimitMiddleware)
app.include_router(matcher_router)
STATIC = Path(__file__).parent / "static"
_con = build_db()
CANDIDATES, JOBS = candidate_rows(_con), job_rows(_con)


class MatchRequest(BaseModel):
    skills: list[str] = Field(default_factory=list)
    resume_text: str = ""
    years_experience: float = 0
    education: str = "BS"
    location: str = ""
    top_k: int = 10


class GuardrailRequest(BaseModel):
    text: str


@app.get("/")
def home():
    return FileResponse(STATIC / "index.html")


@app.get("/api/health")
def health():
    return {"status": "ok", "candidates": len(CANDIDATES), "jobs": len(JOBS)}


@app.get("/api/jobs")
def jobs():
    return JOBS


@app.get("/api/candidates")
def candidates():
    return CANDIDATES


@app.get("/api/features/sql")
def sql_features():
    return feature_summary(_con)


@app.post("/api/match")
def match(req: MatchRequest):
    guard = check_text(req.resume_text)
    if not guard["allowed"]:
        return {"blocked": True, "guardrails": guard, "results": []}
    profile = req.model_dump()
    profile["resume_text"] = guard["sanitized_text"]
    return {"blocked": False, "guardrails": guard,
            "results": rank_jobs(profile, JOBS, top_k=min(req.top_k, len(JOBS)))}


@app.get("/api/fairness")
def fairness(job_id: int = 4):
    job = next((j for j in JOBS if j["id"] == job_id), JOBS[0])
    return fairness_audit(CANDIDATES, job)


@app.post("/api/guardrail/check")
def guardrail(req: GuardrailRequest):
    return check_text(req.text)

# --- Advanced upgrade: live APIs + AI assistant (no keys embedded) ---
from src import live_apis
from src.assistant import ask_assistant


class AssistantRequest(BaseModel):
    question: str


@app.get("/api/live/jobs")
def live_jobs_endpoint(query: str = "", source: str = "all"):
    if source == "all":
        return live_apis.all_live_jobs(query)
    return live_apis.live_jobs(query, source)


@app.get("/api/live/insights")
def live_insights():
    return live_apis.insights()


@app.get("/api/live/define")
def live_define(word: str):
    return live_apis.define(word)


@app.post("/api/assistant")
def assistant(req: AssistantRequest):
    return ask_assistant(req.question, JOBS, CANDIDATES)
