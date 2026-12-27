"""Collect weekly fiction premieres and season premieres available in Spain.

TMDB provider availability is current, not a history of catalogue additions.
"""
import datetime
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

BASE = "https://api.themoviedb.org/3"
# Provider identifiers are discovered from TMDB for Spain, never guessed.
PROVIDERS = {"HBO Max": {"hbo max", "max"}, "Apple TV+": {"apple tv", "apple tv plus", "apple tv+"}, "SkyShowtime": {"skyshowtime"}}
def provider_ids(media):
    payload = fetch_json(f"/watch/providers/{media}", {"watch_region": "ES"})
    mapped = {}
    for platform, names in PROVIDERS.items():
        ids = sorted({row["provider_id"] for row in payload["results"]
                      if row.get("provider_name", "").strip().casefold() in names
                      and isinstance(row.get("provider_id"), int) and row["provider_id"] > 0})
        if ids:
            mapped[platform] = "|".join(map(str, ids))
    return mapped
EXCLUDED_TV = {99, 10762, 10763, 10764, 10766, 10767}
EXCLUDED_MOVIE = {99}
today = datetime.datetime.now(ZoneInfo("Europe/Madrid")).date()
monday = today - datetime.timedelta(days=today.weekday())
sunday = monday + datetime.timedelta(days=6)
start, end = (monday - datetime.timedelta(days=7)).isoformat(), today.isoformat()

def fetch_json(path, params=None):
    query = urllib.parse.urlencode({"api_key": os.environ["TMDB_API_KEY"], "language": "es-ES", **(params or {})})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(f"{BASE}{path}?{query}", timeout=25) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise RuntimeError(f"TMDB HTTP {error.code} ({path})") from None
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise RuntimeError(f"TMDB connection failed ({path})") from None
        time.sleep(2 ** attempt)

def in_week(value):
    return isinstance(value, str) and start <= value[:10] <= end

def eligible(row, media):
    excluded = EXCLUDED_TV if media == "tv" else EXCLUDED_MOVIE
    genres = set(row.get("genre_ids", []))
    if row.get("adult") or excluded.intersection(genres):
        return False
    if (16 in genres and row.get("original_language") == "ja") or (media == "tv" and row.get("original_language") == "tr"):
        return False
    return True

def discover(media, provider, extra):
    excluded = EXCLUDED_TV if media == "tv" else EXCLUDED_MOVIE
    params = {
        "watch_region": "ES", "with_watch_providers": str(provider),
        "with_watch_monetization_types": "flatrate", "include_adult": "false",
        "without_genres": "|".join(map(str, sorted(excluded))),
        "sort_by": "popularity.desc", **extra,
    }
    page = 1
    while True:
        response = fetch_json(f"/discover/{media}", {**params, "page": page})
        for row in response["results"]:
            if eligible(row, media):
                yield row
        if page >= min(response["total_pages"], 30):
            if response["total_pages"] > 30:
                raise RuntimeError("TMDB page limit reached; previous feed retained")
            break
        page += 1

@lru_cache(maxsize=None)
def tv_details(series_id):
    return fetch_json(f"/tv/{series_id}")

def collect_tv(providers=None):
    items = []
    for platform, provider in (provider_ids("tv") if providers is None else providers).items():
        seen = set()
        for row in discover("tv", provider, {"air_date.gte": start, "air_date.lte": end}):
            title = row.get("name")
            if not title:
                continue
            detail = tv_details(row["id"])
            if detail.get("adult") or detail.get("type") in {"Reality", "Talk Show", "News", "Documentary", "Scripted Reality"}:
                continue
            for season in detail.get("seasons", []):
                number = season.get("season_number")
                if not isinstance(number, int) or number < 1 or not in_week(season.get("air_date")):
                    continue
                key = (row["id"], number)
                if key in seen:
                    continue
                seen.add(key)
                items.append({"titulo": f"{title} T{number}", "plataforma": platform, "media": None,
                              "tmdb_id": row["id"], "temporada": number, "fecha": season["air_date"], "origen": "tmdb_temporada"})
    return items

def collect_movies(providers=None):
    items = []
    for platform, provider in (provider_ids("movie") if providers is None else providers).items():
        seen = set()
        for query in (
            {"region": "ES", "with_release_type": "4", "release_date.gte": start, "release_date.lte": end},
            {"primary_release_date.gte": start, "primary_release_date.lte": end},
        ):
            for row in discover("movie", provider, query):
                title = row.get("title")
                if not title or row["id"] in seen:
                    continue
                date = row.get("release_date") or ""
                if "region" in query:
                    dates = fetch_json(f"/movie/{row['id']}/release_dates")
                    candidates = [r["release_date"][:10] for region in dates.get("results", [])
                                  if region.get("iso_3166_1") == "ES"
                                  for r in region.get("release_dates", []) if r.get("type") == 4
                                  and isinstance(r.get("release_date"), str) and in_week(r["release_date"])]
                    if not candidates:
                        continue
                    date = min(candidates)
                if not in_week(date):
                    continue
                seen.add(row["id"])
                items.append({"titulo": title, "plataforma": platform, "media": None, "tmdb_id": row["id"],
                              "fecha": date, "origen": "digital_ES" if "region" in query else "estreno_original"})
    return items

def main():
    tv, movies = provider_ids("tv"), provider_ids("movie")
    series, cine = collect_tv(tv), collect_movies(movies)
    payload = {"semana": f"{monday.isoformat()} a {sunday.isoformat()}", "series": series, "cine": cine, "tmdb_coverage": {p: {"tv": p in tv, "movie": p in movies} for p in PROVIDERS}}
    path = Path("data/tmdb-candidate.json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"OK: {len(series)} series/temporadas, {len(cine)} películas ({payload['semana']})")

if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("Update failed:", type(error).__name__)
        raise SystemExit(1) from None
