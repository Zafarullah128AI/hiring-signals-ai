"""Generate deterministic sample data for hiring-signals-ai.

Uses a fixed random seed (42) so every run produces identical CSV files.
All names are fictional; no real people or companies are represented.
"""

import csv
import random
from pathlib import Path

SEED = 42

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"

FIRST_NAMES = [
    "Ayesha", "Bilal", "Chen", "Dana", "Emeka", "Fatima", "Gabriel", "Hana",
    "Ibrahim", "Julia", "Kofi", "Lena", "Mateo", "Nadia", "Oliver", "Priya",
    "Quinn", "Rosa", "Stefan", "Tara", "Umar", "Vera", "Waleed", "Ximena",
    "Yusuf", "Zainab", "Anders", "Beatriz", "Carlos", "Dalia",
]
LAST_NAMES = [
    "Ahmed", "Brown", "Costa", "Dubois", "Evans", "Fischer", "Garcia",
    "Haddad", "Ivanov", "Johnson", "Khan", "Lopez", "Mensah", "Novak",
    "Osei", "Patel", "Qureshi", "Rossi", "Smith", "Tanaka", "Uddin",
    "Vargas", "Weber", "Xu", "Yilmaz", "Zhang", "Ali", "Berg", "Costa",
    "Demir",
]

SKILLS = [
    "Python", "SQL", "Machine Learning", "Data Analysis", "FastAPI",
    "Pandas", "scikit-learn", "NLP", "Deep Learning", "Statistics",
    "Git", "Docker", "REST APIs", "JavaScript", "React", "Excel",
    "Data Visualization", "Cloud Computing", "Testing", "Communication",
]

EDUCATION_LEVELS = ["BS", "MS", "PhD"]
LOCATIONS = [
    "Karachi", "Lahore", "Islamabad", "Remote", "Dubai",
    "London", "Berlin", "Toronto", "Singapore", "Nawabshah",
]

JOB_TITLES = [
    "Machine Learning Intern", "Data Analyst", "Python Developer",
    "AI Engineer", "Backend Developer", "Data Scientist",
    "NLP Engineer", "Full Stack Developer", "ML Engineer",
    "Research Assistant",
]
SENIORITY_LEVELS = ["Intern", "Junior", "Mid", "Senior"]


def generate_candidates(rng: random.Random, count: int = 30) -> list[dict]:
    """Create `count` fictional candidate rows."""
    # Pair first/last names deterministically, all fictional.
    name_pairs = list(zip(FIRST_NAMES, LAST_NAMES))
    rng.shuffle(name_pairs)

    candidates = []
    for i in range(count):
        first, last = name_pairs[i]
        skill_count = rng.randint(3, 6)
        skills = rng.sample(SKILLS, skill_count)
        candidates.append(
            {
                "id": i + 1,
                "name": f"{first} {last}",
                "skills": ",".join(skills),
                "years_experience": rng.randint(0, 10),
                "education": rng.choice(EDUCATION_LEVELS),
                "location": rng.choice(LOCATIONS),
            }
        )
    return candidates


def generate_jobs(rng: random.Random, count: int = 10) -> list[dict]:
    """Create `count` fictional job rows."""
    jobs = []
    for i in range(count):
        skill_count = rng.randint(3, 5)
        required_skills = rng.sample(SKILLS, skill_count)
        jobs.append(
            {
                "id": i + 1,
                "title": JOB_TITLES[i],
                "required_skills": ",".join(required_skills),
                "seniority": rng.choice(SENIORITY_LEVELS),
                "location": rng.choice(LOCATIONS),
            }
        )
    return jobs


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    rng = random.Random(SEED)
    candidates = generate_candidates(rng, count=30)
    jobs = generate_jobs(rng, count=10)

    write_csv(RAW_DIR / "candidates.csv", candidates)
    write_csv(RAW_DIR / "jobs.csv", jobs)

    print(f"Wrote {len(candidates)} candidates to {RAW_DIR / 'candidates.csv'}")
    print(f"Wrote {len(jobs)} jobs to {RAW_DIR / 'jobs.csv'}")


if __name__ == "__main__":
    main()
