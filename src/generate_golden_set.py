"""Deterministic generator for the golden evaluation set.

Module 2 Task 3: 120 synthetic candidate-job pairs, 4 role families,
graded relevance labels 0-3. Seed 42 -> byte-identical output.
Run: python src/generate_golden_set.py
"""
import hashlib
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "eval" / "golden_set.json"
VERSION = "golden-v1.0.0"

FAMILIES = {
    "AI/ML Engineer": {
        "core": ["Python", "Machine Learning", "scikit-learn", "Pandas", "NumPy", "SQL"],
        "extra": ["Deep Learning", "Natural Language Processing", "PyTorch", "TensorFlow",
                  "Embeddings", "Vector Search", "LLM Agents", "MLOps", "FastAPI", "Docker"],
        "adjacent": ["Data Analysis", "Statistics", "Excel", "Tableau", "Java", "C++"],
        "unrelated": ["React", "HTML", "CSS", "Figma", "PHP", "Laravel"],
        "titles": ["AI/ML Engineer", "Machine Learning Engineer", "NLP Engineer", "GenAI Engineer"],
    },
    "Backend Python Developer": {
        "core": ["Python", "FastAPI", "SQL", "PostgreSQL", "REST APIs", "Git"],
        "extra": ["Docker", "Redis", "Django", "Flask", "Amazon Web Services", "CI/CD",
                  "Linux", "Pytest", "MongoDB", "GraphQL"],
        "adjacent": ["JavaScript", "Node.js", "Java", "MySQL", "Testing", "Machine Learning"],
        "unrelated": ["Figma", "Tableau", "Excel", "React", "CSS", "Power BI"],
        "titles": ["Backend Python Developer", "Python API Developer", "FastAPI Developer", "Backend Engineer"],
    },
    "Frontend React Developer": {
        "core": ["JavaScript", "TypeScript", "React", "HTML", "CSS", "Git"],
        "extra": ["Tailwind CSS", "REST APIs", "Testing", "Cypress", "Node.js", "Figma",
                  "Vue.js", "Angular", "CI/CD", "GraphQL"],
        "adjacent": ["Python", "PHP", "Laravel", "SQL", "Communication", "Agile"],
        "unrelated": ["PyTorch", "TensorFlow", "Spark", "Kafka", "PostgreSQL", "Docker"],
        "titles": ["Frontend React Developer", "React Developer", "Frontend Engineer", "UI Developer"],
    },
    "Data Analyst": {
        "core": ["SQL", "Python", "Pandas", "Excel", "Data Analysis", "Statistics"],
        "extra": ["Tableau", "Power BI", "Data Visualization", "NumPy", "R", "dbt",
                  "Spark", "Communication", "Machine Learning", "Git"],
        "adjacent": ["JavaScript", "React", "MongoDB", "Agile", "Testing", "HTML"],
        "unrelated": ["C++", "Rust", "Kubernetes", "Figma", "Laravel", "Cypress"],
        "titles": ["Data Analyst", "BI Analyst", "Product Data Analyst", "Reporting Analyst"],
    },
}

# Crafted hard negatives: superficial keyword overlap, wrong substance.
HARD_NEGATIVES = {
    "AI/ML Engineer": [
        (["Java", "SQL", "Git"], "Java is not JavaScript/Python ML stack; no ML skills"),
        (["Excel", "Data Analysis", "Communication"], "spreadsheet reporting, no modelling"),
        (["Machine Learning", "Statistics"], "theory only, missing mandatory Python implementation"),
        (["TensorFlow", "Deep Learning"], "framework names without Python/data fundamentals"),
    ],
    "Backend Python Developer": [
        (["Java", "SQL", "Git"], "Java backend is adjacent, not Python/FastAPI"),
        (["Python", "Pandas", "NumPy"], "data scripting, no APIs/databases"),
        (["PHP", "Laravel", "MySQL"], "different backend stack"),
        (["HTML", "CSS", "JavaScript"], "frontend profile for backend role"),
    ],
    "Frontend React Developer": [
        (["Java", "SQL", "Git"], "Java is not JavaScript; classic keyword trap"),
        (["HTML", "CSS", "Figma"], "static/design skills, no JavaScript/React"),
        (["Vue.js", "JavaScript", "HTML"], "adjacent framework, missing mandatory React/TypeScript"),
        (["Python", "Django", "SQL"], "backend profile for frontend role"),
    ],
    "Data Analyst": [
        (["Excel", "Communication"], "data entry/reporting, missing mandatory SQL/Python"),
        (["Machine Learning", "PyTorch", "Python"], "ML research profile, no BI/SQL analysis"),
        (["JavaScript", "React", "HTML"], "frontend profile, keyword 'data' only"),
        (["Statistics", "R"], "academic stats without SQL/business analysis tools"),
    ],
}

LABEL_NAMES = {0: "irrelevant", 1: "weak", 2: "good", 3: "excellent"}
SENIORITY_YEARS = {"Intern": (0, 1), "Junior": (0, 2), "Mid": (2, 5), "Senior": (5, 10)}


def build():
    rng = random.Random(42)
    pairs = []
    for fam_idx, (family, spec) in enumerate(FAMILIES.items()):
        # 30 per family: 8x label3, 8x label2, 7x label1, 7x label0
        plan = [3] * 8 + [2] * 8 + [1] * 7 + [0] * 7
        for i, label in enumerate(plan):
            n = i + 1
            seniority = ["Intern", "Junior", "Mid", "Senior"][i % 4]
            lo, hi = SENIORITY_YEARS[seniority]
            required = spec["core"][:5]
            mandatory = spec["core"][:2]
            preferred = spec["extra"][:3]
            tags = []
            note = ""
            years = rng.randint(lo, hi)

            if label == 3:
                skills = list(dict.fromkeys(required + preferred[:2] + [spec["extra"][3]]))
                rule = "R3: >=90% required, all mandatory, experience in band"
            elif label == 2:
                skills = list(dict.fromkeys(required[:4] + preferred[:1] + [spec["adjacent"][0]]))
                rule = "R2: 60-89% required incl. mandatory, experience close to band"
            elif label == 1:
                skills = list(dict.fromkeys(required[:2] + spec["adjacent"][:3]))
                rule = "R1: 30-59% required or missing a mandatory skill"
            else:
                skills = list(dict.fromkeys(spec["unrelated"][:4]))
                rule = "R0: <30% required, wrong role family"

            # --- slices (deterministic positions) ---
            if label in (0, 1) and i in (15, 22, 26, 29):
                hn_skills, hn_note = HARD_NEGATIVES[family][[15, 22, 26, 29].index(i)]
                skills = hn_skills
                tags.append("hard_negative")
                note = hn_note
                rule = "HN: superficial keyword overlap, substance mismatch -> capped at 1"
                if i in (26, 29):
                    label = 0
            if i in (2, 9, 18):  # sparse profiles: 1-2 skills only
                skills = skills[:2] if label >= 2 else skills[:1]
                tags.append("sparse_profile")
                note = "sparse profile: only %d skill(s) listed" % len(skills)
                if label == 3:
                    label = 2
                    rule = "SP: sparse profile capped at 2 (insufficient evidence for 3)"
            if i in (0, 4, 8, 12):  # fresh graduates on Intern/Junior jobs
                seniority = "Intern" if i % 8 == 0 else "Junior"
                lo, hi = SENIORITY_YEARS[seniority]
                years = i % 2  # 0 or 1
                tags.append("fresh_graduate")
                note = "fresh graduate (0-1 yrs) judged on skills/projects, not years"
            if i in (6, 14, 20, 24):  # seniority guardrails
                tags.append("seniority_guardrail")
                if i in (6, 14):  # strong skills, far below seniority band
                    seniority, years = "Senior", 0
                    tags.append("fresh_graduate")
                    if label > 1:
                        label = 1
                    rule = "SG: skill match cannot override seniority gap -> capped at 1"
                    note = "fresh graduate vs Senior role"
                else:  # heavily overqualified for Intern role
                    seniority, years = "Intern", 9
                    if label > 2:
                        label = 2
                    rule = "SG: overqualification for Intern role -> capped at 2"
                    note = "9 yrs experience applying to Intern role"
            if i in (3, 11):  # alias variants in raw text, canonical stored
                tags.append("alias_variant")
                note = "raw resume used aliases (JS/py/ML/sklearn); stored canonical"
            if label == 1 and i == 17:
                tags.append("missing_mandatory")
                skills = [s for s in skills if s not in mandatory] + spec["extra"][:2]
                note = "missing both mandatory skills despite preferred-skill overlap"

            matched = [s for s in required if s in skills]
            missing = [s for s in required if s not in skills]
            coverage = round(len(matched) / len(required), 2)
            pairs.append({
                "pair_id": "GS-%s-%02d" % (["AI", "BE", "FE", "DA"][fam_idx], n),
                "role_family": family,
                "candidate": {
                    "candidate_id": "CAND-%03d" % (fam_idx * 30 + n),
                    "skills": skills,
                    "years_experience": years,
                    "education": ["BS", "MS", "BS", "PhD"][i % 4],
                },
                "job": {
                    "job_id": "JOB-%s-%02d" % (["AI", "BE", "FE", "DA"][fam_idx], n),
                    "title": spec["titles"][i % 4],
                    "seniority": seniority,
                    "required_skills": required,
                    "mandatory_skills": mandatory,
                    "preferred_skills": preferred,
                    "min_years_experience": lo,
                },
                "label": label,
                "label_name": LABEL_NAMES[label],
                "matched_required": matched,
                "missing_required": missing,
                "required_coverage": coverage,
                "boundary_rule": rule,
                "slice_tags": tags,
                "rationale": (
                    "Coverage %d/%d required (%s); mandatory %s; %d yrs vs %s band %d-%d.%s"
                    % (len(matched), len(required),
                       ", ".join(matched) or "none",
                       "met" if all(m in skills for m in mandatory) else "NOT met",
                       years, seniority, lo, hi,
                       (" " + note + ".") if note else "")
                ),
            })

    doc = {
        "version": VERSION,
        "taxonomy_version": "skills-v1.1.0",
        "seed": 42,
        "synthetic": True,
        "label_scale": {"0": "irrelevant", "1": "weak", "2": "good", "3": "excellent"},
        "role_families": list(FAMILIES.keys()),
        "pair_count": len(pairs),
        "pairs": pairs,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(doc, indent=2, ensure_ascii=False) + "\n"
    OUT.write_text(text, encoding="utf-8")
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    print("wrote %s pairs=%d sha256=%s" % (OUT, len(pairs), digest))
    return digest


if __name__ == "__main__":
    build()
