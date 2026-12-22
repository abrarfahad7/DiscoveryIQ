"""Build a private, resumable TMDB identity audit for a MovieLens 1M catalog."""
import argparse
import csv
import hashlib
import io
import json
import os
import re
import threading
import time
import unicodedata
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

from .data import connect

ARCHIVE = "ml-32m.zip"
DIGEST = "e4a68655d7386b8f95f2f2424b2ff975dfdd15ffd59e0d864a14dca43e99d6ee"


def source(folder):
    path = folder / ARCHIVE
    if not path.exists():
        with httpx.stream("GET", "https://files.grouplens.org/datasets/movielens/" + ARCHIVE,
                          timeout=100) as response, path.open("xb") as out:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                out.write(chunk)
    with path.open("rb") as file:
        if hashlib.file_digest(file, "sha256").hexdigest() != DIGEST:
            raise ValueError("Check or replace the MovieLens 32M archive")
    with zipfile.ZipFile(path) as archive:
        with archive.open("ml-32m/links.csv") as file:
            return {int(r["movieId"]): r for r in csv.DictReader(io.TextIOWrapper(file))}


class Provider:
    def __init__(self, client):
        self.client = client
        self.lock = threading.Lock()
        self.next = 0

    def fetch(self, path, **params):
        for attempt in range(4):
            with self.lock:
                time.sleep(max(0, self.next - time.monotonic()))
                self.next = time.monotonic() + 0.075
            try:
                response = self.client.get(path, params=params)
                if response.status_code == 404:
                    return {}
                if response.status_code == 429:
                    with self.lock:
                        self.next = time.monotonic() + int(response.headers.get("retry-after", 60))
                    continue
                if response.status_code in (401, 403):
                    raise ValueError("TMDB access denied")
                return response.raise_for_status().json()
            except (httpx.HTTPError, json.JSONDecodeError):
                time.sleep(2 ** attempt)
        raise TimeoutError("Provider unavailable")

    def verify(self, row):
        movie_id, title, link = row
        imdb = "tt" + link["imdbId"] if link.get("imdbId") else None
        candidate = int(link.get("tmdbId") or 0)
        report = dict(id=movie_id, title=title, expected=imdb, source=candidate)
        try:
            data = self.fetch(f"movie/{candidate}") if candidate else {}
            if imdb and data.get("imdb_id") != imdb:
                found = self.fetch("find/" + imdb, external_source="imdb_id").get("movie_results", [])
                if len(found) == 1:
                    data = self.fetch(f"movie/{found[0]['id']}")
            if not data:
                return dict(report, status="missing")
            ok = bool(imdb and data.get("imdb_id") == imdb and not data.get("adult"))
            return dict(report, status="linked" if ok else "review", tmdb=data["id"],
                        imdb=data.get("imdb_id"), name=data["title"], original=data.get("original_title"),
                        date=data.get("release_date"), poster=bool(data.get("poster_path")))
        except TimeoutError:
            return dict(report, status="error")


def audit(folder):
    links = source(folder)
    with connect() as db:
        movies = db.execute("select id,title from movies where id<=3952 order by id").fetchall()
    if len(movies) != 3883 or links[260]["tmdbId"] != "11":
        raise ValueError("Expected the MovieLens 1M catalog and 32M link file")
    file = folder / "identities.jsonl"
    done = set()
    if file.exists():
        for line in file.read_text(encoding="utf8").splitlines():
            r = json.loads(line)
            if r["status"] != "error":
                done.add((r["id"], r["title"]))
    jobs = [(i,t,links.get(i,{})) for i,t in movies if (i,t) not in done]
    headers = {"Authorization": "Bearer " + os.environ["TMDB_READ_TOKEN"]}
    with httpx.Client(base_url="https://api.themoviedb.org/3/", headers=headers, timeout=12) as client:
        provider = Provider(client)
        with file.open("a", encoding="utf8") as out, ThreadPoolExecutor(6) as pool:
            for record in pool.map(provider.verify, jobs):
                print(json.dumps(record), file=out, flush=True)


def words(text):
    # A secondary veto, never an affirmative match. Catalog IDs can be reassigned.
    normalized = unicodedata.normalize("NFKD", text.casefold())
    return set(re.findall(r"[a-z0-9]+", normalized)) - set(
        "and the a an of in to is la le des der die el das il los i l au de un".split())


def identity(record, reviewed, source_title=""):
    # An explicit null review vetoes a suspect source match. Never infer a remake
    # from proximity alone, or attach an ID to another edition of the catalog.
    key = str(record["id"])
    title = record["title"]
    if key in reviewed:
        choice = reviewed[key]
        if not choice or choice["title"] != title:
            return None
        return (record["id"], title, choice["tmdb"], choice.get("imdb"), "reviewed")
    year = re.search(r"\((\d{4})\)\s*$", title)
    released = (record.get("date") or "")[:4]
    if (record["status"] != "linked" or not year or not released.isdigit()
            or abs(int(year[1]) - int(released)) > 3):
        return None
    candidates = f"{source_title} {record['name']} {record.get('original') or ''}"
    if not words(title[:year.start()]) & words(candidates):
        return None
    return (record["id"], title, record["tmdb"], record["imdb"], "imdb")


def install(folder):
    records = {r["id"]: r for r in map(json.loads, (folder / "identities.jsonl")
                                       .read_text(encoding="utf8").splitlines())}
    source(folder)  # Verify the archive again before reading the newer titles.
    with zipfile.ZipFile(folder / ARCHIVE) as archive:
        with archive.open("ml-32m/movies.csv") as file:
            titles = {int(r["movieId"]): r["title"] for r in csv.DictReader(io.TextIOWrapper(file, encoding="utf8"))}
    path = folder / "reviewed.json"
    reviewed = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    with connect() as db:
        movies = dict(db.execute("select id,title from movies where id<=3952").fetchall())
        if {i: r["title"] for i, r in records.items()} != movies or not movies:
            raise ValueError("Catalog changed or audit is incomplete")
        if any(r["status"] == "error" for r in records.values()):
            raise ValueError("Retry provider errors before installing")
        rows = [m for i, r in records.items() if (m := identity(r, reviewed, titles.get(i, "")))]
        if len(rows) < len(movies) * 0.9:
            raise ValueError("Unexpectedly low coverage. Check source data before replacing matches.")
        db.execute("lock table movie_identities in exclusive mode")
        db.execute("delete from movie_identities where movie_id<=3952")
        with db.cursor().copy("""
            copy movie_identities(movie_id,catalog_title,tmdb_id,imdb_id,method) from stdin
        """) as out:
            for row in rows:
                out.write_row(row)
    print(f"Installed {len(rows)} identities for {len(movies)} movies")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", action="store_true", help="Publish a completed audit")
    args = parser.parse_args()
    directory = Path(os.getenv("AUDIT_DIR", "data/audit"))
    directory.mkdir(exist_ok=True, parents=True)
    if args.install:
        install(directory)
    else:
        audit(directory)
