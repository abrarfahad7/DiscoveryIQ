"""Optional private catalog expansion. Fetch before opening the write transaction."""
import argparse
import io
import os
import csv
import re
import zipfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import httpx
from .audit import Provider, source, ARCHIVE
from .data import connect


def modern(folder, count):
    links = source(folder)
    with zipfile.ZipFile(folder / ARCHIVE) as archive:
        with archive.open("ml-32m/movies.csv") as f:
            ids = {int(r["movieId"]) for r in csv.DictReader(io.TextIOWrapper(f, encoding="utf8"))
                   if re.search(r"\(20[0-9]{2}\)$", r["title"]) and int(r["movieId"]) > 3952}
        with archive.open("ml-32m/ratings.csv") as f:
            next(f)
            votes = Counter(int(line.split(b",", 2)[1]) for line in f)
    return {int(links[i]["tmdbId"]): "tt" + links[i]["imdbId"]
            for i, _ in Counter({i: votes[i] for i in sorted(ids)}).most_common(count)
            if links.get(i, {}).get("tmdbId") and links[i]["imdbId"]}


def save_facts(db, mid, item):
    db.execute("""insert into release_info values(%s,%s,%s,%s,%s,%s,now())
                  on conflict(movie_id) do update set language=excluded.language,
                  countries=excluded.countries, score=excluded.score, votes=excluded.votes,
                  overview=excluded.overview, updated=now()""",
               (mid, item["original_language"], item.get("origin_country", []),
                item["vote_average"], item["vote_count"], item["overview"]))


def backfill(provider):
    """Resume missing metadata in small transactions without changing chart positions."""
    with connect() as db:
        rows = db.execute("""
            select i.movie_id, i.tmdb_id, i.imdb_id
            from movie_identities i join movies m on m.id=i.movie_id and i.catalog_title=m.title
            left join release_info f on f.movie_id=m.id
            where i.kind='movie' and f.movie_id is null order by i.movie_id
        """).fetchall()

    def lookup(row):
        mid, tid, imdb = row
        item = provider.fetch(f"movie/{tid}")
        if item.get("id") == tid and not item.get("adult") and (not imdb or item.get("imdb_id") == imdb):
            return mid, item

    updated = 0
    with ThreadPoolExecutor(5) as pool:
        for start in range(0, len(rows), 100):
            verified = list(filter(None, pool.map(lookup, rows[start:start+100])))
            with connect() as db:
                for mid, item in verified:
                    save_facts(db, mid, item)
            updated += len(verified)
            print(f"Filled {updated} of {len(rows)} missing records", flush=True)
    return updated


def install(db, items, charts):
    db.execute("select pg_advisory_xact_lock(60403885)")
    db.execute("delete from charts")
    for item in items:
        tid = item["id"]
        row = db.execute("select movie_id from movie_identities where kind='movie' and tmdb_id=%s order by movie_id limit 1",
                         (tid,)).fetchone()
        mid = row[0] if row else 1000000000 + tid
        if not row:
            title = f'{item["title"]} ({item["release_date"][:4]})'
            db.execute("insert into movies values (%s,%s)", (mid, title))
            db.execute("""insert into movie_identities(movie_id,catalog_title,tmdb_id,method)
                          values(%s,%s,%s,'tmdb')""", (mid, title, tid))
            for genre in item["genres"]:
                name = {"Science Fiction": "Sci-Fi", "Family": "Children's"}.get(genre["name"], genre["name"])
                db.execute("insert into genres values(%s) on conflict do nothing", (name,))
                db.execute("insert into movie_genres values(%s,%s) on conflict do nothing", (mid, name))
        save_facts(db, mid, item)
        for shelf, ranks in charts.items():
            if tid in ranks:
                db.execute("insert into charts values(%s,%s,%s)", (shelf, ranks[tid], mid))
    db.execute("update serving_revision set version=gen_random_uuid()")


def refresh(provider, targets):
    charts = {}
    for shelf, path in [("trending", "trending/movie/week"), ("popular", "movie/popular"),
                        ("upcoming", "movie/upcoming"), ("now", "movie/now_playing")]:
        ranks = {r["id"]: i for i, r in enumerate(provider.fetch(path, region="US")["results"])
                 if not r.get("adult") and (shelf != "upcoming" or
                                            r.get("release_date", "") > date.today().isoformat())}
        charts[shelf] = ranks
        for tid in ranks:
            targets.setdefault(tid, None)

    def detail(tid):
        item = provider.fetch(f"movie/{tid}")
        if (item.get("id") == tid and not item.get("adult") and item.get("release_date")
                and (not targets[tid] or item.get("imdb_id") == targets[tid])):
            return item

    with ThreadPoolExecutor(5) as pool:
        items = list(filter(None, pool.map(detail, targets)))
    if not items:
        raise ValueError("No usable details")
    with connect() as db:
        install(db, items, charts)
    print(f"Updated {len(items)} titles")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--modern", type=int, default=0)
    parser.add_argument("--daily", action="store_true")
    parser.add_argument("--backfill", action="store_true")
    args = parser.parse_args()
    if args.daily:
        with connect() as db:
            if db.execute("""select exists(select from charts join release_info using(movie_id)
                             where updated > now()-interval '1 day')""").fetchone()[0]:
                raise SystemExit()
    targets = modern(Path(os.environ["AUDIT_DIR"]), args.modern) if args.modern else {}
    headers = {"Authorization": "Bearer " + os.environ["TMDB_READ_TOKEN"]}
    with httpx.Client(base_url="https://api.themoviedb.org/3/", headers=headers, timeout=12) as client:
        if args.backfill:
            backfill(Provider(client))
        else:
            refresh(Provider(client), targets)
