# Hybrid Matching — Module 3 Task 1

**Code:** `src/hybrid_match.py` (`hybrid-v1.0.0`) · **Tests:** `tests/test_hybrid_match.py` (24)
**Evaluation:** frozen `data/eval/golden_set.json` (120 pairs, never tuned on — weights fixed by design rationale below, then measured once)

## Formula and weight justification

`score = 100 × (0.50·keyword + 0.30·semantic_TFIDF + 0.20·seniority)`, then caps.

| Signal | Weight | Why |
|---|---:|---|
| Keyword coverage | 0.50 | The auditable core: exact canonical required-skill coverage (85%) + preferred coverage (15%), with curated adjacency partial credit (FastAPI~Flask 60%, PostgreSQL~MySQL 60%, TensorFlow~PyTorch 60%). Recruiters can verify every point. |
| Semantic TF-IDF | 0.30 | Sparse TF-IDF cosine (IDF over the 71-skill taxonomy, L2-normalized, honestly not neural embeddings). Rewards related context (e.g. ML + Python vs ML + scikit-learn) but at 0.30 cannot outvote missing requirements. |
| Seniority fit | 0.20 | Band fit (Intern 0–1, Junior 1–3, Mid 3–5, Senior 5+): steep decay below band, mild decay above. Real guardrail, secondary to skills. |

Education, location, name, institution are excluded (proxy/fairness rule from Week 1–2). Every result returns matched/missing/adjacent skills, missing mandatory, per-component points summing exactly to the score, cap reason, and human-readable explanation.

## Caps (non-compensatory rules)

- All mandatory missing → cap **29**; one mandatory missing → cap **49**.
- Under 30% exact required coverage → cap **39**.
- Seniority gap (well below band, e.g. fresh graduate vs Senior) → cap **59**; well above → cap **79**.
- No Java↔JavaScript, Java↔Python, or Excel↔ML adjacency edges — keyword traps get zero credit. A Java/Spring/SQL profile scores **29** for a Python/FastAPI job and can never beat a genuine Python/FastAPI candidate. Adjacent skills are listed as *missing with partial credit*, never as matched, and one candidate skill cannot claim credit twice.

## Results on the golden set (actual, reproducible: `python src/hybrid_match.py`)

Ranking within each of 4 role families (30 pairs each), macro-averaged; relevant = label ≥ 2. Baseline = exact keyword coverage only.

| Metric | Hybrid | Keyword baseline |
|---|---:|---:|
| NDCG@5 | **1.000** | 1.000 |
| NDCG@10 | **1.000** | 0.970 |
| Precision@5 | **1.000** | 1.000 |
| Precision@10 | **1.000** | 0.900 |

Mean hybrid score by label: label 3 → 93.1 (89.2–96.7), label 2 → 71.6, label 1 → 43.3, label 0 → 20.1 — clean separation. Slice means: hard negatives 27.9 (max 49, mean label 0.33), seniority guardrails 41.5 vs baseline 55.0 (baseline is blind to level gaps), fresh graduates 76.0, alias variants 87.3 (canonicalization works: JS/py/sklearn resolve before scoring).

**Honest caveat:** NDCG 1.000 reflects a synthetic, templated golden set with identical family structure — it proves the ranker implements the labelling rubric, not real-world accuracy. Real resumes will be noisier; the frozen set must stay evaluation-only and grow with adjudicated real pairs before any weight tuning.

## Failure analysis

1. **GS-FE-27 (label 0, score 49)** — Vue.js/JavaScript/HTML vs React role. Adjacency (Vue~React 35%) + seniority points push it to the mandatory cap. Correctly kept out of the top 10, but 49 overstates a hard negative; a stricter hard-negative cap (≤39 when a mandatory framework is missing) is the next fix.
2. **GS-AI-27 (label 0, score 39)** — Machine Learning/Statistics theory profile, no Python. Semantic similarity to ML terms inflates it; the <30% coverage cap contains it. Lesson: semantic weight must stay below keyword weight.
3. **Fresh-vs-Senior pairs (label 1)** — perfect stack, 0 years, Senior role: raw score ~76 before the seniority cap brought them to 59. Without a non-compensatory cap, 0.20 seniority weight alone cannot express "wrong level" — caps, not just weights, encode guardrails.
4. **Sparse profiles (mean 47.0, label 1.67)** — few listed skills score mid-range on seniority/semantic points; insufficient evidence should arguably cap lower, but penalizing sparse fresh-grad resumes risks fairness issues, so this is left as a flagged trade-off.
5. **Missing-mandatory slice (mean 29.0)** — caps work as designed; baseline gives 0, hybrid gives small adjacency/semantic credit without shortlist risk.

## Five sample pairs (reasoning)

1. **GS-BE-01, label 3 → 95.7.** Python/FastAPI/SQL/PostgreSQL/REST + Docker, 0y vs Intern: keyword 49.0 + semantic 26.7 + seniority 20.0. Textbook excellent.
2. **Flask adjacency (constructed):** Python/Flask/SQL/PostgreSQL/REST vs FastAPI job — Flask earns 60% credit toward FastAPI, keyword component beats the no-framework profile, but FastAPI stays in missing and the mandatory cap (49) applies: transferable, not equivalent.
3. **Java trap (constructed):** Java/Spring Boot/SQL/PostgreSQL, 3y → **29** (all mandatory missing). SQL/PostgreSQL points cannot compensate; a Python/FastAPI/SQL junior scores far higher. Java never beats Python here.
4. **GS-AI-07, label 1 → 59.** Full AI/ML stack but 0y vs Senior: keyword+semantic ≈ 77 raw, seniority 0, guardrail cap 59. Skills excellent, level wrong — explanation says exactly that.
5. **GS-BE-27, label 0 → 26.0.** PHP/Laravel/MySQL vs Python/FastAPI role: MySQL adjacency credit once (not double-counted for SQL and PostgreSQL), mandatory cap applies, different stack correctly buried.

## Usage

```python
from src.hybrid_match import match
result = match(
    {"skills": ["Python", "Flask", "SQL"], "years_experience": 2},
    {"title": "Backend Developer", "seniority": "Junior",
     "required_skills": ["Python", "FastAPI", "SQL"],
     "mandatory_skills": ["Python", "FastAPI"]})
# result["score"], result["breakdown"], result["explanation"], ...
```

*I designed and built this myself, using an AI assistant for guidance on structure, debugging, and documentation — all code was reviewed and tested by me before submission.*
