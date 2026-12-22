"""Fairness audit over the synthetic candidate pool.

Scores every candidate against one job, then compares mean score and
selection rate (share scoring at/above the pool's 75th percentile) across
location and education groups. The min/max selection-rate ratio is compared
with the four-fifths (0.80) reference used in adverse-impact screening.
Caveat surfaced in the output: n=30 synthetic profiles, so this is a
method demonstration, not a statistically powered audit.
"""
import statistics
from collections import defaultdict

from src.matching import score_candidate_for_job


def _group_stats(rows, key, threshold):
    groups = defaultdict(list)
    for r in rows:
        groups[r[key]].append(r["score"])
    out = []
    for name, scores in sorted(groups.items()):
        out.append({
            "group": name, "n": len(scores),
            "mean_score": round(statistics.mean(scores), 2),
            "selection_rate": round(sum(s >= threshold for s in scores) / len(scores), 3),
        })
    rates = [g["selection_rate"] for g in out if g["n"] >= 2]
    ratio = round(min(rates) / max(rates), 3) if rates and max(rates) > 0 else None
    return {"groups": out, "disparity_ratio": ratio,
            "four_fifths_flag": (ratio is not None and ratio < 0.80)}


def fairness_audit(candidates, job):
    rows = [{**c, "score": score_candidate_for_job(c, job)} for c in candidates]
    scores = sorted(r["score"] for r in rows)
    threshold = scores[int(0.75 * (len(scores) - 1))]
    return {
        "job": {"id": job["id"], "title": job["title"]},
        "pool_size": len(rows),
        "selection_threshold_top_quartile": threshold,
        "by_location": _group_stats(rows, "location", threshold),
        "by_education": _group_stats(rows, "education", threshold),
        "caveat": "Synthetic pool of 30 fictional candidates; small groups make "
                  "rates noisy. Method demo only - not a powered fairness audit.",
    }
