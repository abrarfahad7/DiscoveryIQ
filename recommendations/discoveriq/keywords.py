"""Bounded TMDB keyword enrichment. Search text is never passed to the provider."""
import argparse
from concurrent.futures import ThreadPoolExecutor

from .data import connect
from .remote import provider


def store(db, mid, payload):
    tags = sorted({k["name"].strip().casefold()
                   for k in payload.get("keywords", payload.get("results", []))
                   if k.get("name", "").strip()})
    db.execute("""insert into title_keywords(movie_id,tags) values(%s,%s)
                on conflict(movie_id) do update set tags=excluded.tags,fetched=now()""", (mid,tags))


def backfill(limit=150):
    with connect() as db:
        targets = db.execute("""
            select i.movie_id,i.kind,i.tmdb_id from movie_identities i
            left join title_info t using(movie_id) left join title_keywords k using(movie_id)
            left join release_info f using(movie_id)
            where k.movie_id is null
            order by (t.details_updated is not null) desc,
                row_number() over(partition by i.kind, f.language order by f.votes desc nulls last,i.movie_id),
                f.votes desc nulls last,i.movie_id limit %s
        """,(limit,)).fetchall()
    client = provider()

    def fetch(target):
        mid,kind,tid = target
        result = client.fetch(f"{kind}/{tid}/keywords")
        return mid,tid,result

    with ThreadPoolExecutor(5) as pool:
        for start in range(0,len(targets),100):
            batch = list(pool.map(fetch,targets[start:start+100]))
            with connect() as db:
                for mid,tid,payload in batch:
                    if payload.get("id")==tid:
                        store(db,mid,payload)
            print(f"Checked {start+len(batch)} of {len(targets)} titles",flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=150)
    backfill(parser.parse_args().limit)
