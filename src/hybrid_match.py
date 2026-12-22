"""Hybrid candidate-job matching (Placement.pk Module 3, Task 1).

Score = 100 * (0.50*keyword + 0.30*semantic_tfidf + 0.20*seniority),
then mandatory/coverage caps. Weights justified in docs/hybrid_matching.md:
keyword coverage is the auditable core signal (0.50), sparse TF-IDF cosine
adds related-skill context without overpowering exact requirements (0.30),
and seniority fit is a real but secondary guardrail (0.20). Education,
location, name and other proxy features are deliberately excluded.

Pure standard library: TF-IDF is computed over the versioned skill taxonomy
(each canonical skill + aliases = one document), L2-normalized, cosine in
[0, 1]. Honestly labelled sparse TF-IDF, not neural embeddings.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

try:  # package or direct-module import
    from src.normalize import TAXONOMY, normalize_skills
except ImportError:  # pragma: no cover
    from normalize import TAXONOMY, normalize_skills

ROOT = Path(__file__).resolve().parents[1]
WEIGHTS = {"keyword": 0.50, "semantic_tfidf": 0.30, "seniority": 0.20}
MODEL_VERSION = "hybrid-v1.0.0"

# Curated adjacency: partial credit only, never a mandatory substitute in
# spirit (caps still apply). Deliberately NO Java<->JavaScript, Java<->Python,
# Excel<->Machine Learning edges: those are keyword traps, not adjacency.
ADJACENCY: dict[str, dict[str, float]] = {
    "FastAPI": {"Flask": 0.6, "Django": 0.5},
    "Flask": {"FastAPI": 0.6, "Django": 0.6},
    "Django": {"Flask": 0.6, "FastAPI": 0.5},
    "PostgreSQL": {"MySQL": 0.6, "SQL": 0.7},
    "MySQL": {"PostgreSQL": 0.6, "SQL": 0.7},
    "SQL": {"PostgreSQL": 0.7, "MySQL": 0.7},
    "TensorFlow": {"PyTorch": 0.6},
    "PyTorch": {"TensorFlow": 0.6},
    "React": {"Vue.js": 0.35, "Angular": 0.35},
    "Vue.js": {"React": 0.35},
    "Pandas": {"NumPy": 0.4},
    "NumPy": {"Pandas": 0.4},
    "REST APIs": {"FastAPI": 0.4, "Flask": 0.4, "Django": 0.4},
    "Docker": {"Kubernetes": 0.5},
    "Kubernetes": {"Docker": 0.5},
}

SENIORITY_BANDS = {  # (min_years, max_years_inclusive_or_None)
    "Intern": (0, 1), "Junior": (1, 3), "Mid": (3, 5),
    "Senior": (5, None), "Lead": (7, None),
}


def _tokens(skill: str) -> list[str]:
    return re.findall(r"[a-z0-9+#.]+", skill.lower())


def _build_idf() -> dict[str, float]:
    docs = []
    for canonical, aliases in TAXONOMY.items():
        toks = set(_tokens(canonical))
        for alias in aliases:
            toks.update(_tokens(alias))
        docs.append(toks)
    df = Counter(tok for doc in docs for tok in doc)
    n = len(docs)
    return {tok: math.log((1 + n) / (1 + count)) + 1.0 for tok, count in df.items()}


_IDF = _build_idf()
_DEFAULT_IDF = math.log(1 + len(TAXONOMY)) + 1.0


def _tfidf_vector(skills: list[str]) -> dict[str, float]:
    counts: Counter = Counter()
    for skill in skills:
        # Canonical name tokens only: aliases would let "JS" inflate a
        # JavaScript job doc; canonicalization already resolved aliases.
        counts.update(_tokens(skill))
    vec = {tok: (1 + math.log(c)) * _IDF.get(tok, _DEFAULT_IDF)
           for tok, c in counts.items()}
    norm = math.sqrt(sum(v * v for v in vec.values()))
    return {tok: v / norm for tok, v in vec.items()} if norm else {}


def semantic_similarity(candidate_skills, job_skills) -> float:
    """L2-normalized TF-IDF cosine in [0, 1]; 0.0 on empty input."""
    a = _tfidf_vector(normalize_skills(candidate_skills))
    b = _tfidf_vector(normalize_skills(job_skills))
    if not a or not b:
        return 0.0
    if len(a) > len(b):
        a, b = b, a
    return max(0.0, min(1.0, sum(v * b.get(tok, 0.0) for tok, v in a.items())))


def seniority_fit(years, seniority: str | None, min_years=None) -> float:
    """1.0 inside the band; steep decay below, mild decay above."""
    try:
        years = float(years or 0)
    except (TypeError, ValueError):
        years = 0.0
    band = SENIORITY_BANDS.get(str(seniority or "").strip().title())
    if band is None:
        lo = float(min_years or 0)
        return 1.0 if years >= lo else max(0.0, 1.0 - 0.25 * (lo - years))
    lo, hi = band
    if min_years is not None:
        lo = max(lo, float(min_years))
    if years < lo:
        return max(0.0, 1.0 - 0.25 * (lo - years))
    if hi is not None and years > hi:
        return max(0.55, 1.0 - 0.06 * (years - hi))  # overqualified, not rejected
    return 1.0


def _coverage(candidate: set[str], wanted: list[str]):
    """Exact coverage + adjacency partial credit. Returns (score, matched,
    adjacent_matches, missing). Adjacency never counts as matched."""
    if not wanted:
        return 1.0, [], [], []
    matched, adjacent, missing, total = [], [], [], 0.0
    used_neighbours: set[str] = set()
    for skill in wanted:
        if skill in candidate:
            matched.append(skill); total += 1.0; continue
        best, via = 0.0, None
        for neighbour, credit in ADJACENCY.get(skill, {}).items():
            if neighbour in candidate and neighbour not in used_neighbours and credit > best:
                best, via = credit, neighbour
        if via:
            adjacent.append({"required": skill, "via": via, "credit": best})
            used_neighbours.add(via)
            total += best
            missing.append(skill)  # adjacent is partial credit, not a match
        else:
            missing.append(skill)
    return total / len(wanted), matched, adjacent, missing


def keyword_score(candidate_skills, job: dict) -> float:
    """Keyword-only baseline signal (also the hybrid's keyword component
    without adjacency is available via exact_coverage in match())."""
    cand = set(normalize_skills(candidate_skills))
    required = normalize_skills(job.get("required_skills"))
    return len(cand & set(required)) / len(required) if required else 0.0


def match(parsed_resume: dict, job: dict) -> dict:
    """Score one parsed resume against one job. Never raises on messy input.

    parsed_resume: {skills, years_experience, ...} (Module 2 parser output;
    raw skill strings are canonicalized here too).
    job: {title, required_skills, mandatory_skills, preferred_skills,
          seniority, min_years_experience}
    Returns score 0-100 plus full explanation/breakdown summing to score.
    """
    parsed_resume = parsed_resume or {}
    job = job or {}
    cand_list = normalize_skills(parsed_resume.get("skills"))
    cand = set(cand_list)
    required = normalize_skills(job.get("required_skills"))
    mandatory = normalize_skills(job.get("mandatory_skills")) or required[:2]
    preferred = normalize_skills(job.get("preferred_skills"))

    req_cov, matched, adjacent, missing = _coverage(cand, required)
    exact_cov = len(cand & set(required)) / len(required) if required else 0.0
    pref_cov, matched_pref, _, missing_pref = _coverage(cand, preferred)
    keyword = 0.85 * req_cov + 0.15 * pref_cov if preferred else req_cov
    semantic = semantic_similarity(cand_list, required + preferred)
    seniority = seniority_fit(parsed_resume.get("years_experience"),
                              job.get("seniority"),
                              job.get("min_years_experience"))

    missing_mandatory = [s for s in mandatory if s not in cand]
    components = {"keyword": keyword, "semantic_tfidf": semantic,
                  "seniority": seniority}
    raw = 100 * sum(WEIGHTS[k] * v for k, v in components.items())

    # Caps: a missing mandatory skill cannot be compensated by semantic
    # similarity or seniority. This is what stops Java/Spring or Excel
    # profiles outranking genuine Python/FastAPI candidates.
    cap, cap_reason = None, None
    if mandatory and len(missing_mandatory) == len(mandatory):
        cap, cap_reason = 29.0, "all mandatory skills missing"
    elif missing_mandatory:
        cap, cap_reason = 49.0, f"mandatory missing: {', '.join(missing_mandatory)}"
    if exact_cov < 0.30 and (cap is None or cap > 39.0):
        cap, cap_reason = 39.0, "under 30% exact required coverage"
    # Seniority guardrail cap: perfect stack cannot erase a large level gap
    # (fresh graduate vs Senior labelled <=1 in the golden set).
    band = SENIORITY_BANDS.get(str(job.get("seniority") or "").strip().title())
    try:
        years = float(parsed_resume.get("years_experience") or 0)
    except (TypeError, ValueError):
        years = 0.0
    if band and years < band[0] - 2 and (cap is None or cap > 59.0):
        cap, cap_reason = 59.0, "seniority gap: well below role band"
    elif band and band[1] is not None and years > band[1] + 5 and (cap is None or cap > 79.0):
        cap, cap_reason = 79.0, "seniority gap: well above role band"
    score = min(raw, cap) if cap is not None else raw
    cap_adjustment = round(score - raw, 2)

    contributions = {k: round(100 * WEIGHTS[k] * v, 2)
                     for k, v in components.items()}
    contributions["cap_adjustment"] = cap_adjustment
    # Reconcile rounding so breakdown sums exactly to the reported score.
    score = round(score, 2)
    contributions["keyword"] = round(
        contributions["keyword"] + score - sum(contributions.values()), 2)

    reasons = [f"Matched {len(matched)}/{len(required)} required skills"
               + (f": {', '.join(matched)}" if matched else "")]
    if adjacent:
        reasons.append("Adjacent partial credit: " + ", ".join(
            f"{a['via']}~{a['required']} ({a['credit']:.0%})" for a in adjacent))
    if missing:
        reasons.append(f"Missing required: {', '.join(missing)}")
    if cap_reason:
        reasons.append(f"Score capped at {cap:.0f}: {cap_reason}")
    reasons.append(
        f"Seniority fit {seniority:.0%} "
        f"({parsed_resume.get('years_experience') or 0}y vs "
        f"{job.get('seniority') or 'unspecified'})")

    return {
        "score": score,
        "model_version": MODEL_VERSION,
        "weights": dict(WEIGHTS),
        "components": {k: round(v, 4) for k, v in components.items()},
        "breakdown": contributions,
        "matched_skills": matched,
        "missing_skills": missing,
        "adjacent_matches": adjacent,
        "matched_preferred": matched_pref,
        "missing_preferred": missing_pref,
        "missing_mandatory": missing_mandatory,
        "exact_required_coverage": round(exact_cov, 4),
        "cap_applied": cap,
        "cap_reason": cap_reason,
        "seniority_fit": round(seniority, 4),
        "explanation": reasons,
    }


def evaluate(pairs: list[dict]) -> dict:
    """Rank within each role family; macro-average NDCG/Precision.

    Baseline = exact keyword coverage only (no adjacency/semantic/
    seniority/caps). Relevant = label >= 2. Deterministic tie-break pair_id.
    """
    def metrics(ranked_labels):
        def dcg(labels, k):
            return sum((2 ** rel - 1) / math.log2(i + 2)
                       for i, rel in enumerate(labels[:k]))
        out = {}
        ideal = sorted(ranked_labels, reverse=True)
        for k in (5, 10):
            out[f"ndcg@{k}"] = dcg(ranked_labels, k) / dcg(ideal, k) if dcg(ideal, k) else 0.0
            out[f"precision@{k}"] = sum(1 for r in ranked_labels[:k] if r >= 2) / k
        return out

    families: dict[str, list[dict]] = {}
    for pair in pairs:
        families.setdefault(pair["role_family"], []).append(pair)
    per_family, scored = {}, []
    for family, items in sorted(families.items()):
        rows = []
        for p in items:
            hybrid = match(p["candidate"], p["job"])["score"]
            baseline = 100 * keyword_score(p["candidate"]["skills"], p["job"])
            rows.append((p, hybrid, baseline))
            scored.append((p, hybrid, baseline))
        per_family[family] = {
            "hybrid": metrics([p["label"] for p, _, _ in
                               sorted(rows, key=lambda r: (-r[1], r[0]["pair_id"]))]),
            "keyword_baseline": metrics([p["label"] for p, _, _ in
                                         sorted(rows, key=lambda r: (-r[2], r[0]["pair_id"]))]),
        }
    keys = ["ndcg@5", "ndcg@10", "precision@5", "precision@10"]
    macro = {model: {k: round(sum(per_family[f][model][k] for f in per_family)
                               / len(per_family), 4) for k in keys}
             for model in ("hybrid", "keyword_baseline")}
    slices = {}
    for tag in ("hard_negative", "sparse_profile", "fresh_graduate",
                "seniority_guardrail", "alias_variant", "missing_mandatory"):
        subset = [(p, h, b) for p, h, b in scored if tag in p["slice_tags"]]
        if subset:
            slices[tag] = {
                "n": len(subset),
                "hybrid_mean_score": round(sum(h for _, h, _ in subset) / len(subset), 2),
                "baseline_mean_score": round(sum(b for _, _, b in subset) / len(subset), 2),
                "mean_label": round(sum(p["label"] for p, _, _ in subset) / len(subset), 2),
            }
    failures = sorted(scored, key=lambda r: -abs(r[1] / 100 * 3 - r[0]["label"]))[:8]
    return {"macro_average_by_family": macro, "per_family": per_family,
            "slices": slices,
            "largest_errors": [{"pair_id": p["pair_id"], "label": p["label"],
                                "hybrid_score": h, "baseline_score": round(b, 2),
                                "slice_tags": p["slice_tags"],
                                "rationale": p["rationale"]}
                               for p, h, b in failures]}


if __name__ == "__main__":
    doc = json.loads((ROOT / "data/eval/golden_set.json").read_text())
    print(json.dumps(evaluate(doc["pairs"]), indent=2))
