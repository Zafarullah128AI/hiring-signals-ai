"""Hybrid candidate-job ranking with explainable score breakdowns.

Signals (weights sum to 1.0):
  * TF-IDF semantic similarity  (0.35) - scikit-learn TfidfVectorizer vectors
    + cosine similarity. These are sparse TF-IDF semantic vectors, honestly
    labelled: not neural sentence embeddings.
  * Skill coverage              (0.35) - |candidate ∩ required| / |required|
  * Experience fit              (0.15) - closeness to seniority target years
  * Education                   (0.10) - ordinal BS/MS/PhD, capped contribution
  * Location match              (0.05) - exact or Remote-friendly

Every result carries the per-signal contribution and human-readable reasons
(explainable AI), so a recruiter can see *why* a job ranked where it did.
"""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

WEIGHTS = {"tfidf_semantic": 0.35, "skill_coverage": 0.35,
           "experience_fit": 0.15, "education": 0.10, "location": 0.05}
EDU_RANK = {"BS": 1, "MS": 2, "PhD": 3}


def _skill_set(s):
    if isinstance(s, (list, tuple)):
        return {x.strip().lower() for x in s if x.strip()}
    return {x.strip().lower() for x in str(s).split(",") if x.strip()}


def _experience_fit(years, target):
    if years >= target:
        return max(0.6, 1.0 - 0.04 * (years - target))  # slight over-qualification decay
    return max(0.0, 1.0 - 0.25 * (target - years))


def rank_jobs(profile: dict, jobs: list, top_k: int = 10) -> list:
    cand_skills = _skill_set(profile.get("skills", []))
    cand_text = " ".join(sorted(cand_skills)) + " " + (profile.get("resume_text") or "")
    job_texts = [f"{j['title']} {j['required_skills'].replace(',', ' ')}" for j in jobs]
    vec = TfidfVectorizer(stop_words="english")
    matrix = vec.fit_transform([cand_text] + job_texts)
    sims = cosine_similarity(matrix[0:1], matrix[1:]).ravel()

    years = float(profile.get("years_experience") or 0)
    edu = EDU_RANK.get(str(profile.get("education", "BS")).upper(), 1)
    loc = str(profile.get("location", "")).strip().lower()

    results = []
    for job, sim in zip(jobs, sims):
        required = _skill_set(job["required_skills"])
        matched = sorted(cand_skills & required)
        missing = sorted(required - cand_skills)
        coverage = len(matched) / len(required) if required else 0.0
        exp_fit = _experience_fit(years, job.get("target_years", 1))
        edu_score = edu / 3.0
        job_loc = str(job["location"]).lower()
        loc_score = 1.0 if loc and (loc == job_loc or job_loc == "remote" or loc == "remote") else 0.3
        signals = {"tfidf_semantic": float(sim), "skill_coverage": coverage,
                   "experience_fit": exp_fit, "education": edu_score, "location": loc_score}
        contributions = {k: round(WEIGHTS[k] * v * 100, 2) for k, v in signals.items()}
        score = round(sum(contributions.values()), 2)
        reasons = []
        if matched:
            reasons.append(f"Matches {len(matched)}/{len(required)} required skills: {', '.join(matched)}")
        if missing:
            reasons.append(f"Missing: {', '.join(missing)}")
        reasons.append(
            f"Experience {years:g}y vs {job['seniority']} target ~{job.get('target_years',1)}y")
        if loc_score == 1.0:
            reasons.append(f"Location compatible ({job['location']})")
        results.append({
            "job_id": job["id"], "title": job["title"], "seniority": job["seniority"],
            "location": job["location"], "required_skills": job["required_skills"],
            "score": score, "signals": {k: round(v, 3) for k, v in signals.items()},
            "contributions": contributions, "matched_skills": matched,
            "missing_skills": missing, "reasons": reasons,
        })
    return sorted(results, key=lambda r: r["score"], reverse=True)[:top_k]


def score_candidate_for_job(candidate: dict, job: dict) -> float:
    profile = {"skills": candidate["skills"], "years_experience": candidate["years_experience"],
               "education": candidate["education"], "location": candidate["location"]}
    return rank_jobs(profile, [job], top_k=1)[0]["score"]
