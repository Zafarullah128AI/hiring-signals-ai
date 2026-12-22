"""Module 3 Task 3 — FastAPI matching service tests (TestClient).

Run: python tests/test_api.py   or   python -m pytest tests/test_api.py
"""
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from src import api as api_module  # noqa: E402
from src.api import app  # noqa: E402

VALID = {
    "candidate": {"skills": ["Python", "FastAPI", "SQL", "Pytest"],
                  "years_experience": 3},
    "job": {"title": "Backend Python Developer",
            "required_skills": ["Python", "FastAPI", "SQL", "Docker"],
            "mandatory_skills": ["Python", "FastAPI"],
            "preferred_skills": ["AWS"],
            "seniority": "Mid"},
}


def client() -> TestClient:
    return TestClient(app)


def test_healthz():
    with client() as c:
        r = c.get("/healthz")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["model_version"] == "hybrid-v1.0"
    assert body["taxonomy_skills"] >= 40
    assert body["resources_loaded"] is True


def test_valid_match_full_contract():
    with client() as c:
        r = c.post("/api/v1/match", json=VALID)
    assert r.status_code == 200, r.text
    body = r.json()
    assert 0 <= body["score"] <= 100
    assert body["matched_skills"] == ["Python", "FastAPI", "SQL"]
    assert body["missing_skills"] == ["Docker"]
    assert body["missing_mandatory"] == []
    assert body["model_version"] == "hybrid-v1.0"
    assert body["taxonomy_version"]
    assert body["request_id"]
    assert body["latency_ms"] >= 0
    assert abs(sum(body["breakdown"].values()) - body["score"]) < 0.01
    assert body["explanation"]


def test_aliases_canonicalized():
    payload = copy.deepcopy(VALID)
    payload["candidate"]["skills"] = ["py", "fast-api", "postgres"]
    with client() as c:
        body = c.post("/api/v1/match", json=payload).json()
    assert "Python" in body["matched_skills"]
    assert "FastAPI" in body["matched_skills"]


def test_mandatory_cap_over_http():
    payload = {"candidate": {"skills": ["Java", "Spring Boot", "Oracle"],
                             "years_experience": 6},
               "job": {"required_skills": ["Python", "FastAPI"],
                       "mandatory_skills": ["Python", "FastAPI"],
                       "seniority": "Senior"}}
    with client() as c:
        body = c.post("/api/v1/match", json=payload).json()
    assert body["score"] <= 29
    assert body["cap_applied"] == 29
    assert set(body["missing_mandatory"]) == {"Python", "FastAPI"}


def test_request_id_echoed():
    with client() as c:
        r = c.post("/api/v1/match", json=VALID,
                   headers={"X-Request-ID": "req-abc-123"})
    assert r.json()["request_id"] == "req-abc-123"


def test_deterministic_same_input_same_score():
    with client() as c:
        a = c.post("/api/v1/match", json=VALID).json()
        b = c.post("/api/v1/match", json=VALID).json()
    assert a["score"] == b["score"]
    assert a["request_id"] != b["request_id"]


def test_resources_loaded_once_across_requests():
    before = api_module._load_count
    with client() as c:
        for _ in range(5):
            assert c.post("/api/v1/match", json=VALID).status_code == 200
            assert c.get("/healthz").status_code == 200
    assert api_module._load_count == max(before, 1)


def test_missing_candidate_422():
    with client() as c:
        assert c.post("/api/v1/match", json={"job": VALID["job"]}).status_code == 422


def test_missing_required_skills_422():
    payload = copy.deepcopy(VALID)
    del payload["job"]["required_skills"]
    with client() as c:
        assert c.post("/api/v1/match", json=payload).status_code == 422


def test_empty_required_skills_422():
    payload = copy.deepcopy(VALID)
    payload["job"]["required_skills"] = []
    with client() as c:
        assert c.post("/api/v1/match", json=payload).status_code == 422


def test_unknown_field_rejected_422():
    payload = copy.deepcopy(VALID)
    payload["candidate"]["name"] = "Proxy Feature"  # extra=forbid, no proxies
    with client() as c:
        assert c.post("/api/v1/match", json=payload).status_code == 422


def test_wrong_types_422():
    payload = copy.deepcopy(VALID)
    payload["candidate"]["skills"] = "Python"
    payload["candidate"]["years_experience"] = "three"
    with client() as c:
        assert c.post("/api/v1/match", json=payload).status_code == 422


def test_negative_experience_422():
    payload = copy.deepcopy(VALID)
    payload["candidate"]["years_experience"] = -1
    with client() as c:
        assert c.post("/api/v1/match", json=payload).status_code == 422


def test_invalid_seniority_422():
    payload = copy.deepcopy(VALID)
    payload["job"]["seniority"] = "Wizard"
    with client() as c:
        assert c.post("/api/v1/match", json=payload).status_code == 422


def test_blank_skill_422():
    payload = copy.deepcopy(VALID)
    payload["candidate"]["skills"] = ["Python", "   "]
    with client() as c:
        assert c.post("/api/v1/match", json=payload).status_code == 422


def test_over_100_total_skills_422():
    payload = {"candidate": {"skills": [f"Skill{i}" for i in range(60)]},
               "job": {"required_skills": [f"Req{i}" for i in range(41)]}}
    with client() as c:
        r = c.post("/api/v1/match", json=payload)
    assert r.status_code == 422
    assert "100" in r.text


def test_exactly_100_total_skills_ok():
    payload = {"candidate": {"skills": ["Python"] * 59 + ["SQL"]},
               "job": {"required_skills": ["Python"] + [f"Req{i}" for i in range(39)]}}
    with client() as c:
        assert c.post("/api/v1/match", json=payload).status_code == 200


def test_oversized_body_422():
    payload = copy.deepcopy(VALID)
    payload["job"]["title"] = "x" * 200
    big = {"candidate": {"skills": ["Python " + "y" * 90] * 100},
           "job": {"required_skills": ["Python"]}}
    with client() as c:
        # >50 KB raw body even though each field looks plausible
        raw = ('{"candidate":{"skills":["' + "z" * 60000 +
               '"]},"job":{"required_skills":["Python"]}}')
        r = c.post("/api/v1/match", content=raw,
                   headers={"Content-Type": "application/json"})
        assert r.status_code == 422
        assert "exceeds" in r.text
        assert c.post("/api/v1/match", json=big).status_code in (200, 422)
        assert c.post("/api/v1/match", json=payload).status_code == 200


def test_malformed_json_422():
    with client() as c:
        r = c.post("/api/v1/match", content="{not json",
                   headers={"Content-Type": "application/json"})
    assert r.status_code == 422


def test_openapi_docs_available():
    with client() as c:
        spec = c.get("/openapi.json").json()
        assert "/api/v1/match" in spec["paths"]
        assert "/healthz" in spec["paths"]
        assert c.get("/docs").status_code == 200


def test_showcase_app_mounts_v1_endpoints():
    from app.main import app as showcase_app
    with TestClient(showcase_app) as c:
        assert c.get("/healthz").status_code == 200
        assert c.get("/api/health").status_code == 200  # existing route intact
        r = c.post("/api/v1/match", json=VALID)
        assert r.status_code == 200
        assert r.json()["model_version"] == "hybrid-v1.0"


if __name__ == "__main__":
    tests = [(n, f) for n, f in sorted(globals().items())
             if n.startswith("test_") and callable(f)]
    for name, fn in tests:
        fn()
        print(f"PASS {name}")
    print(f"\n{len(tests)}/{len(tests)} tests passed")
