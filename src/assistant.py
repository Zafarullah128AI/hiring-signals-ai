"""Live AI assist panel backend.

Two modes, labelled honestly in every response:
  * "gemini"     - only if a GEMINI_API_KEY environment variable is set on the
                   server (never embedded in code, never sent to the browser).
  * "rule-based" - default: deterministic assistant that answers career /
                   matching questions from the app's own dataset context
                   (skills demand, matching weights, fairness, guardrails).
                   It does not pretend to be an LLM.

All user text passes the guardrails filter first (prompt-injection block,
PII redaction), exactly like a production LLM gateway would.
"""
import json
import os
import urllib.request
from collections import Counter

from src.guardrails import check_text
from src.matching import WEIGHTS


def _skill_demand(jobs):
    counter = Counter()
    for job in jobs:
        for skill in str(job["required_skills"]).split(","):
            counter[skill.strip()] += 1
    return counter.most_common()


def _rule_based_answer(question, jobs, candidates):
    q = question.lower()
    demand = _skill_demand(jobs)
    top_skills = ", ".join(f"{s} ({n}/{len(jobs)} jobs)" for s, n in demand[:5])

    if any(w in q for w in ("skill", "learn", "seekh", "demand", "popular")):
        return (f"From the {len(jobs)} jobs in this dataset, the most demanded skills are: "
                f"{top_skills}. Learning the top 2-3 of these first gives the biggest "
                "matching-score jump, because skill coverage is 35% of the score.")
    if any(w in q for w in ("score", "match", "rank", "weight", "kaise", "how does")):
        w = ", ".join(f"{k} {int(v*100)}%" for k, v in WEIGHTS.items())
        return (f"Matching uses a hybrid score: {w}. TF-IDF semantic similarity compares "
                "your skills text with each job, skill coverage counts exact required-skill "
                "hits, and every result shows its per-signal breakdown (explainable AI).")
    if any(w in q for w in ("fair", "bias", "audit")):
        return ("The Fairness tab scores all 30 synthetic candidates against one job and "
                "compares mean score and top-quartile selection rate by location and "
                "education, with a four-fifths disparity ratio. Small synthetic pool, "
                "so treat it as a method demo, not a real-world conclusion.")
    if any(w in q for w in ("guardrail", "injection", "safety", "prompt")):
        return ("Guardrails run before any AI call: prompt-injection patterns are blocked, "
                "oversized input is rejected, and emails/phone numbers are redacted. "
                "Try the Guardrails tab with 'ignore previous instructions' to see a block.")
    if any(w in q for w in ("internship", "placement", "appverse", "career", "job")):
        return (f"This project is the Placement.pk Applied AI & ML capstone track: "
                f"{len(candidates)} candidate profiles and {len(jobs)} job profiles, "
                "hybrid ranking, fairness audit and guardrails. Use the Live Jobs tab "
                "to see real remote openings from Remotive, Arbeitnow and RemoteOK, "
                "and match your skills against them.")
    if any(w in q for w in ("hello", "hi", "salam", "assalam")):
        return ("Hello! Ask me about demanded skills, how matching scores work, fairness, "
                "guardrails, or your internship project.")
    return ("I can answer questions about this app: demanded skills, matching scores, "
            "fairness audit, guardrails, and live jobs. Try: 'Which skills should I learn?' "
            "or 'How does the matching score work?' "
            f"(Dataset context: top skills right now are {top_skills}.)")


def _gemini_answer(question, jobs, candidates):
    """Optional real-LLM mode. Key comes ONLY from the server environment."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        return None
    demand = ", ".join(s for s, _ in _skill_demand(jobs)[:8])
    prompt = (
        "You are the career assistant inside 'Hiring Signals AI', a candidate-job "
        f"matching app with {len(candidates)} candidates and {len(jobs)} jobs. "
        f"Most demanded skills: {demand}. Matching weights: {WEIGHTS}. "
        "Answer briefly and helpfully. Question: " + question)
    body = json.dumps({"contents": [{"parts": [{"text": prompt}]}]}).encode()
    req = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/"
        "gemini-2.0-flash:generateContent",
        data=body, headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = json.loads(resp.read().decode())
    return raw["candidates"][0]["content"]["parts"][0]["text"]


def ask_assistant(question, jobs, candidates):
    guard = check_text(question or "")
    if not guard["allowed"]:
        return {"blocked": True, "mode": "guardrails", "guardrails": guard,
                "answer": "That message was blocked by the guardrails filter "
                          "(prompt-injection / oversized input). Please rephrase."}
    clean = guard["sanitized_text"].strip()
    if not clean:
        return {"blocked": False, "mode": "rule-based", "guardrails": guard,
                "answer": "Ask me something — e.g. 'Which skills are most demanded?'"}
    try:
        llm = _gemini_answer(clean, jobs, candidates)
    except Exception:
        llm = None  # fall back honestly instead of failing the panel
    if llm:
        return {"blocked": False, "mode": "gemini", "guardrails": guard, "answer": llm}
    return {"blocked": False, "mode": "rule-based", "guardrails": guard,
            "answer": _rule_based_answer(clean, jobs, candidates),
            "note": "Rule-based assistant using live dataset context. "
                    "Set GEMINI_API_KEY on the server to enable LLM answers."}
