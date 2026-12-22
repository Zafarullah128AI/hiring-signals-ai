"""Live free no-key API integrations with honest live/fallback labelling.

Every integration returns {"source": ..., "live": bool, "data": ...}.
If the network call fails (offline, rate-limited, API down) we return a small
built-in sample and set live=False so the UI can label it "fallback sample"
instead of pretending it is live data.

Verified working from the build VM on 2026-12-22:
  Remotive, Arbeitnow, RemoteOK (jobs), Open-Meteo (weather),
  GitHub REST (public repo stats), Hacker News Algolia (tech news),
  Free Dictionary API, open.er-api.com (currency rates).
REST Countries v3.1/v5 and frankfurter were tested and rejected
(deprecated / 404), so they are intentionally not used.

No API keys are required or embedded anywhere in this module.
"""
import json
import time
import urllib.request

TIMEOUT = 8
_CACHE = {}
CACHE_TTL = 300  # seconds


def _fetch_json(url, timeout=TIMEOUT):
    """Fetch JSON. Injectable in tests via monkeypatching this function."""
    req = urllib.request.Request(url, headers={"User-Agent": "hiring-signals-ai/2.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _cached(key, loader):
    now = time.time()
    hit = _CACHE.get(key)
    if hit and now - hit[0] < CACHE_TTL:
        return hit[1]
    result = loader()
    _CACHE[key] = (now, result)
    return result


def _wrap(source, live, data, note=""):
    return {"source": source, "live": live,
            "label": "LIVE" if live else "FALLBACK SAMPLE",
            "note": note, "data": data}


# ---------------------------------------------------------------- jobs APIs
_FALLBACK_JOBS = [
    {"title": "AI/ML Intern (sample)", "company": "Sample Co", "location": "Remote",
     "url": "", "tags": ["python", "machine learning"], "source_api": "fallback"},
    {"title": "Python Developer (sample)", "company": "Sample Labs", "location": "Remote",
     "url": "", "tags": ["python", "fastapi"], "source_api": "fallback"},
]


def _jobs_remotive(query=""):
    url = "https://remotive.com/api/remote-jobs?limit=20"
    if query:
        url += "&search=" + urllib.request.quote(query)
    raw = _fetch_json(url)
    return [{"title": j.get("title", ""), "company": j.get("company_name", ""),
             "location": j.get("candidate_required_location", "Remote"),
             "url": j.get("url", ""), "tags": j.get("tags", [])[:6],
             "source_api": "Remotive"} for j in raw.get("jobs", [])[:20]]


def _jobs_arbeitnow(query=""):
    raw = _fetch_json("https://www.arbeitnow.com/api/job-board-api")
    jobs = [{"title": j.get("title", ""), "company": j.get("company_name", ""),
             "location": j.get("location", ""), "url": j.get("url", ""),
             "tags": j.get("tags", [])[:6], "source_api": "Arbeitnow",
             "remote": bool(j.get("remote"))} for j in raw.get("data", [])]
    if query:
        q = query.lower()
        jobs = [j for j in jobs if q in (j["title"] + " " + " ".join(j["tags"])).lower()]
    return jobs[:20]


def _jobs_remoteok(query=""):
    raw = _fetch_json("https://remoteok.com/api")
    jobs = []
    for j in raw:
        if not isinstance(j, dict) or "position" not in j:
            continue  # first element is a legal/terms notice
        jobs.append({"title": j.get("position", ""), "company": j.get("company", ""),
                     "location": j.get("location", "Remote"), "url": j.get("url", ""),
                     "tags": j.get("tags", [])[:6], "source_api": "RemoteOK"})
    if query:
        q = query.lower()
        jobs = [j for j in jobs if q in (j["title"] + " " + " ".join(j["tags"])).lower()]
    return jobs[:20]


JOB_SOURCES = {"remotive": _jobs_remotive, "arbeitnow": _jobs_arbeitnow,
               "remoteok": _jobs_remoteok}


def live_jobs(query="", source="remotive"):
    loader = JOB_SOURCES.get(source, _jobs_remotive)
    def load():
        try:
            jobs = loader(query)
            if jobs:
                return _wrap(source, True, jobs)
            return _wrap(source, True, [], "API reachable, no jobs matched the query.")
        except Exception as exc:  # network down / API error -> honest fallback
            return _wrap(source, False, _FALLBACK_JOBS,
                         f"Live API unreachable ({type(exc).__name__}); showing sample jobs.")
    return _cached(f"jobs:{source}:{query.lower()}", load)


def all_live_jobs(query=""):
    """Aggregate all three job APIs; each keeps its own live/fallback label."""
    results = [live_jobs(query, s) for s in JOB_SOURCES]
    merged, seen = [], set()
    for r in results:
        for j in r["data"]:
            key = (j["title"].lower(), j["company"].lower())
            if key not in seen:
                seen.add(key)
                merged.append(j)
    return {"sources": [{"source": r["source"], "live": r["live"], "label": r["label"],
                          "count": len(r["data"]), "note": r["note"]} for r in results],
            "jobs": merged}


# ------------------------------------------------------------- other APIs
def weather(lat=26.24, lon=68.44, place="Shaheed Benazirabad"):
    def load():
        try:
            url = (f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                   "&current=temperature_2m,relative_humidity_2m,wind_speed_10m")
            raw = _fetch_json(url)
            cur = raw.get("current", {})
            return _wrap("Open-Meteo", True,
                         {"place": place, "temperature_c": cur.get("temperature_2m"),
                          "humidity_pct": cur.get("relative_humidity_2m"),
                          "wind_kmh": cur.get("wind_speed_10m")})
        except Exception as exc:
            return _wrap("Open-Meteo", False,
                         {"place": place, "temperature_c": None, "humidity_pct": None,
                          "wind_kmh": None},
                         f"Weather API unreachable ({type(exc).__name__}).")
    return _cached(f"weather:{lat}:{lon}", load)


def github_repo(owner="Zafarullah128AI", repo="hireready-ai"):
    def load():
        try:
            raw = _fetch_json(f"https://api.github.com/repos/{owner}/{repo}")
            return _wrap("GitHub REST API", True,
                         {"full_name": raw.get("full_name"), "stars": raw.get("stargazers_count"),
                          "forks": raw.get("forks_count"), "language": raw.get("language"),
                          "url": raw.get("html_url"), "updated_at": raw.get("updated_at")})
        except Exception as exc:
            return _wrap("GitHub REST API", False,
                         {"full_name": f"{owner}/{repo}", "stars": None, "forks": None,
                          "language": None, "url": f"https://github.com/{owner}/{repo}"},
                         f"GitHub API unreachable ({type(exc).__name__}).")
    return _cached(f"github:{owner}/{repo}", load)


def tech_news(query="artificial intelligence"):
    def load():
        try:
            url = ("https://hn.algolia.com/api/v1/search?tags=story&hitsPerPage=8&query="
                   + urllib.request.quote(query))
            raw = _fetch_json(url)
            return _wrap("Hacker News Algolia", True,
                         [{"title": h.get("title"), "url": h.get("url"),
                           "points": h.get("points"), "comments": h.get("num_comments")}
                          for h in raw.get("hits", [])])
        except Exception as exc:
            return _wrap("Hacker News Algolia", False, [],
                         f"News API unreachable ({type(exc).__name__}).")
    return _cached(f"hn:{query.lower()}", load)


def define(word):
    word = (word or "").strip().lower()
    if not word:
        return _wrap("Free Dictionary API", False, None, "Empty word.")
    def load():
        try:
            raw = _fetch_json(f"https://api.dictionaryapi.dev/api/v2/entries/en/{urllib.request.quote(word)}")
            entry = raw[0]
            meanings = [{"part_of_speech": m.get("partOfSpeech"),
                         "definition": m["definitions"][0]["definition"]}
                        for m in entry.get("meanings", [])[:3] if m.get("definitions")]
            return _wrap("Free Dictionary API", True,
                         {"word": entry.get("word"), "phonetic": entry.get("phonetic", ""),
                          "meanings": meanings})
        except Exception as exc:
            return _wrap("Free Dictionary API", False, None,
                         f"Dictionary lookup failed ({type(exc).__name__}).")
    return _cached(f"dict:{word}", load)


def currency(base="USD", symbols=("PKR", "EUR", "GBP")):
    def load():
        try:
            raw = _fetch_json(f"https://open.er-api.com/v6/latest/{base}")
            rates = raw.get("rates", {})
            return _wrap("open.er-api.com", True,
                         {"base": base, "updated": raw.get("time_last_update_utc"),
                          "rates": {s: rates.get(s) for s in symbols}})
        except Exception as exc:
            return _wrap("open.er-api.com", False,
                         {"base": base, "rates": {s: None for s in symbols}},
                         f"Currency API unreachable ({type(exc).__name__}).")
    return _cached(f"fx:{base}", load)


def insights():
    """One call for the Insights tab: weather + GitHub + news + currency."""
    return {"weather": weather(), "github": github_repo(),
            "news": tech_news(), "currency": currency()}
