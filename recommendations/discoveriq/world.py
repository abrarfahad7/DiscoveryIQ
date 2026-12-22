"""Batched, resumable catalog ingestion. A page checkpoint and its rows commit together."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import os
import httpx
from .audit import Provider
from .data import connect

EXAMPLES = [('movie', 1307078), ('movie', 614945), ('tv', 293607)]
LANGUAGES = dict(ko=180, zh=180, hi=150, ja=150, bn=50, ta=60, te=60, ml=55, kn=40,
                 th=60, tr=60, es=70, fr=60, de=45, it=45, pt=40, id=40, ar=40, ur=30, yue=40)


def normalize(kind, r, genres):
    title = r.get("title") or r.get("name")
    if kind not in ("movie", "tv") or not title or r.get("adult") or not 0 < r["id"] < 500000000:
        return None
    try:
        day = date.fromisoformat(r.get("release_date") or r.get("first_air_date") or "")
    except ValueError:
        return None
    names = [g["name"] for g in r.get("genres", [])] or [
        genres[g] for g in r.get("genre_ids", []) if g in genres]
    mapping = {"Science Fiction": "Sci-Fi", "Family": "Children's"}
    return (kind, r["id"], title + f" ({day.year})", r.get("original_title") or r.get("original_name"),
            day, r.get("poster_path"), r.get("backdrop_path"), r.get("popularity"),
            r.get("original_language"), r.get("origin_country") or [],
            r.get("vote_average"), r.get("vote_count"), r.get("overview"),
            sorted({mapping.get(g, g) for g in names}))


def install_batch(db, rows):
    records = {(r[0], r[1]): r for r in rows if r}
    if not records:
        return
    db.execute("select pg_advisory_xact_lock(60403885)")
    with db.cursor() as cur:
        cur.execute("""create temp table incoming(kind text, tid integer, title text, original text,
            day date, poster text, backdrop text, popularity real, lang text, countries text[],
            score real, votes integer, overview text, genres text[], mid int) on commit drop""")
        with cur.copy("""copy incoming(kind,tid,title,original,day,poster,backdrop,popularity,
                       lang,countries,score,votes,overview,genres) from stdin""") as copy:
            for row in records.values():
                copy.write_row(row)
        cur.execute("""
            update incoming x set mid=coalesce(
                (select min(movie_id) from movie_identities where kind=x.kind and tmdb_id=x.tid),
                case when x.kind='movie' then 1000000000 else 1500000000 end+x.tid);
            insert into movies(id,title,kind) select mid,title,kind from incoming on conflict do nothing;
            insert into movie_identities(movie_id,catalog_title,tmdb_id,method,kind)
                select mid,title,tid,'tmdb',kind from incoming on conflict do nothing;
            insert into genres select distinct unnest(genres) from incoming on conflict do nothing;
            insert into movie_genres select mid,unnest(genres) from incoming where mid>=1000000000
                on conflict do nothing;
            insert into release_info(movie_id,language,countries,score,votes,overview)
                select mid,lang,countries,score,votes,overview from incoming
                on conflict(movie_id) do update set score=excluded.score,votes=excluded.votes,
                overview=excluded.overview,updated=now(),
                countries=case when cardinality(excluded.countries)>0 then excluded.countries
                               else release_info.countries end;
            insert into title_info(movie_id,original_title,premiere,poster,backdrop,popularity)
                select mid,original,day,poster,backdrop,popularity from incoming
                on conflict(movie_id) do update set premiere=excluded.premiere,poster=excluded.poster,
                backdrop=excluded.backdrop,popularity=excluded.popularity,original_title=excluded.original_title;
            update serving_revision set version=gen_random_uuid()
        """)


def sources():
    for lang, pages in LANGUAGES.items():
        for kind in ("tv", "movie"):
            yield kind, pages, {"with_original_language": lang}
    for year in range(date.today().year, 1969, -1):
        yield "movie", 165, {"primary_release_year": year}
        yield "tv", 90, {"first_air_date_year": year}


def expand(provider, target):
    with connect() as db:
        install_batch(db, [normalize(k, provider.fetch(f"{k}/{i}"), {}) for k,i in EXAMPLES])
    genres = {k: {g["id"]: g["name"] for g in provider.fetch(f"genre/{k}/list")["genres"]}
              for k in ("movie", "tv")}
    with ThreadPoolExecutor(6) as pool, connect() as db:
        db.autocommit = True
        for kind, pages, filters in sources():
            job = f"seed/{kind}/{filters}"
            prev = db.execute("select progress from sync_state where job=%s", (job,)).fetchone()
            start = (prev[0] if prev else 0) + 1
            if start > pages:
                continue

            def fetch(page):
                return provider.fetch("discover/"+kind, page=page, sort_by="popularity.desc",
                                      include_adult="false", **filters)

            while start <= pages:
                if db.execute("select count(*) from movies").fetchone()[0] >= target:
                    return
                last = min(pages, start+19)
                data = list(pool.map(fetch, range(start, last+1)))
                rows = [normalize(kind, r, genres[kind]) for d in data for r in d["results"]]
                if last >= data[0]["total_pages"]:
                    last = pages
                with db.transaction():
                    install_batch(db, rows)
                    db.execute("""insert into sync_state(job,progress) values(%s,%s)
                               on conflict(job) do update set progress=excluded.progress,refreshed=now()""",
                               (job, last))
                start = last+1
            print(job, db.execute("select count(*) from movies").fetchone()[0], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--target", type=int, default=100000)
    args = parser.parse_args()
    headers = {"Authorization": "Bearer " + os.environ["TMDB_READ_TOKEN"]}
    with httpx.Client(base_url="https://api.themoviedb.org/3/", headers=headers, timeout=15) as client:
        expand(Provider(client), args.target)
