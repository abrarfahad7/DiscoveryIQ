import os
from dataclasses import dataclass

import numpy as np
import psycopg


@dataclass(frozen=True)
class Snapshot:
    movie_ids: np.ndarray
    titles: list[str]
    features: np.ndarray
    # Rows contain user ID, dense movie column, score and UTC epoch microseconds.
    events: np.ndarray


def connect():
    return psycopg.connect(
        host="localhost", port=int(os.getenv("DB_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "discoveriq"),
        user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"],
    )


def load(include_demo=False):
    with connect() as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        movies = db.execute("SELECT id, title, genres FROM catalog WHERE id<1000000000 ORDER BY id").fetchall()
        with db.cursor(name="ratings_snapshot") as cursor:
            cursor.execute("""
                SELECT user_id, movie_id, score,
                       (extract(epoch FROM rated_at) * 1000000)::bigint
                FROM ratings JOIN users ON users.id = ratings.user_id
                WHERE movie_id<1000000000 AND (NOT demo OR %s)
                ORDER BY rated_at, user_id, movie_id
            """, (include_demo,))
            events = np.fromiter(cursor, dtype=np.dtype((np.int64, 4)))

    if not movies or not len(events):
        raise ValueError("Import MovieLens before running recommendations")
    ids, titles, genres = zip(*movies)
    vocabulary = sorted({genre for row in genres for genre in row})
    features = np.array([[g in row for g in vocabulary] for row in genres], dtype=np.float32)
    events[:, 1] = np.searchsorted(ids, events[:, 1])
    return Snapshot(np.array(ids), list(titles), features, events)
