"""Incremental multilingual embedding cache outside the source tree."""
from contextlib import closing
from hashlib import sha256
import os
from pathlib import Path
import sqlite3

import numpy as np
from .data import connect


def corpus():
    with connect() as db:
        return db.execute("""
            select c.id,c.title,c.genres,t.original_title,f.overview
            from catalog c left join title_info t on t.movie_id=c.id
            left join release_info f on f.movie_id=c.id order by c.id
        """).fetchall()


def vectors(records, encoder):
    texts = [" ".join([t, original if original and original not in t else "",
                       ", ".join(genres), overview or ""]).strip()
             for _, t, genres, original, overview in records]
    return cached([r[0] for r in records], texts, encoder, "multilingual-128-v2.sqlite")


def cached(keys, texts, encoder, filename):
    path = Path(os.environ.get("DISCOVER_CACHE", "data/index"))
    path.mkdir(exist_ok=True, parents=True)
    matrix = np.empty((len(keys),384), dtype=np.float32)
    with closing(sqlite3.connect(path / filename,timeout=20)) as db:
        db.execute("create table if not exists vectors(id integer primary key, digest blob, embedding blob)")
        known = {key:i for i,key in enumerate(keys)}
        digests = [sha256(t.encode()).digest() for t in texts]
        pending = set(range(len(keys)))
        for mid, digest, raw in db.execute("select * from vectors"):
            i = known.get(mid)
            if i is not None and digests[i] == digest:
                matrix[i] = np.frombuffer(raw,dtype=np.float32)
                pending.remove(i)
        order = sorted(pending, key=lambda i: len(texts[i]))
        for start in range(0,len(order),32):
            batch = order[start:start+32]
            matrix[batch] = encoder.encode([texts[i] for i in batch])
            db.executemany("insert or replace into vectors values(?,?,?)",
                           [(keys[i],digests[i],matrix[i].tobytes()) for i in batch])
            if start % 1024 == 0:
                db.commit()
                print(f"Encoded {start} of {len(order)} changed titles",flush=True)
        db.commit()
    return matrix


if __name__ == "__main__":
    from .semantic import Encoder
    print(vectors(corpus(), Encoder()).shape)
