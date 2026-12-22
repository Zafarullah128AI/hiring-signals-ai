"""SQL feature engineering with SQLite.

Loads the Week-1 CSVs into SQLite and derives features with SQL
(CASE expressions, string functions, aggregates, window-free grouping)
instead of doing everything in Python — mirroring how feature pipelines
are built close to the data.
"""
import csv
import sqlite3
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
RAW = BASE / "data" / "raw"

EDUCATION_RANK_SQL = "CASE education WHEN 'BS' THEN 1 WHEN 'MS' THEN 2 WHEN 'PhD' THEN 3 ELSE 0 END"
SENIORITY_YEARS_SQL = (
    "CASE seniority WHEN 'Intern' THEN 0 WHEN 'Junior' THEN 1 "
    "WHEN 'Mid' THEN 3 WHEN 'Senior' THEN 5 ELSE 1 END"
)


def build_db() -> sqlite3.Connection:
    con = sqlite3.connect(":memory:", check_same_thread=False)
    con.row_factory = sqlite3.Row
    con.execute(
        "CREATE TABLE candidates (id INTEGER, name TEXT, skills TEXT,"
        " years_experience INTEGER, education TEXT, location TEXT)"
    )
    con.execute(
        "CREATE TABLE jobs (id INTEGER, title TEXT, required_skills TEXT,"
        " seniority TEXT, location TEXT)"
    )
    with open(RAW / "candidates.csv", newline="", encoding="utf-8") as f:
        con.executemany(
            "INSERT INTO candidates VALUES (:id,:name,:skills,:years_experience,:education,:location)",
            list(csv.DictReader(f)),
        )
    with open(RAW / "jobs.csv", newline="", encoding="utf-8") as f:
        con.executemany(
            "INSERT INTO jobs VALUES (:id,:title,:required_skills,:seniority,:location)",
            list(csv.DictReader(f)),
        )
    # Feature views: skill_count via comma counting, ordinal encodings via CASE.
    con.execute(f"""
        CREATE VIEW candidate_features AS
        SELECT id, name, skills, years_experience, education, location,
               LENGTH(skills) - LENGTH(REPLACE(skills, ',', '')) + 1 AS skill_count,
               {EDUCATION_RANK_SQL} AS education_rank,
               CASE WHEN years_experience >= 5 THEN 'experienced'
                    WHEN years_experience >= 2 THEN 'mid' ELSE 'entry' END AS experience_band
        FROM candidates""")
    con.execute(f"""
        CREATE VIEW job_features AS
        SELECT id, title, required_skills, seniority, location,
               LENGTH(required_skills) - LENGTH(REPLACE(required_skills, ',', '')) + 1 AS required_skill_count,
               {SENIORITY_YEARS_SQL} AS target_years
        FROM jobs""")
    return con


def candidate_rows(con):
    return [dict(r) for r in con.execute("SELECT * FROM candidate_features ORDER BY id")]


def job_rows(con):
    return [dict(r) for r in con.execute("SELECT * FROM job_features ORDER BY id")]


def feature_summary(con) -> dict:
    """Aggregate SQL features shown on the dashboard."""
    q = lambda sql: [dict(r) for r in con.execute(sql)]
    return {
        "candidates_by_education": q(
            "SELECT education, COUNT(*) n, ROUND(AVG(years_experience),2) avg_years,"
            " ROUND(AVG(skill_count),2) avg_skills FROM candidate_features GROUP BY education"),
        "candidates_by_location": q(
            "SELECT location, COUNT(*) n, ROUND(AVG(years_experience),2) avg_years"
            " FROM candidate_features GROUP BY location ORDER BY n DESC"),
        "jobs_by_seniority": q(
            "SELECT seniority, COUNT(*) n, ROUND(AVG(required_skill_count),2) avg_required_skills,"
            " AVG(target_years) target_years FROM job_features GROUP BY seniority"),
        "experience_bands": q(
            "SELECT experience_band, COUNT(*) n FROM candidate_features GROUP BY experience_band"),
    }
