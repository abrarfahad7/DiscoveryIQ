"""Publish the offline graph to PostgreSQL for Spring's online ranker."""
import numpy as np

from .data import connect, load
from .model import Ranker

NEIGHBORS = 200


def truncate(ranker):
    """Keep only positive collaborative edges. Genres are a separate fallback."""
    graph = ranker.similarity
    for row in graph:
        keep = ranker.top(row, row <= 0, NEIGHBORS)
        weights = row[keep]
        row.fill(0)
        row[keep] = weights
    return graph


def publish(snapshot):
    model = Ranker(snapshot.features, snapshot.events)
    graph = truncate(model)
    ids = snapshot.movie_ids.tolist()
    with connect() as db, db.cursor() as cursor:
        # Serialize publishers. DELETE keeps the previous version visible to readers.
        cursor.execute("select pg_advisory_xact_lock(60403884)")
        cursor.execute("delete from neighbors")
        cursor.execute("delete from movie_stats")
        with cursor.copy("copy movie_stats(movie_id,votes) from stdin") as copy:
            for record in zip(ids, model.counts.tolist()):
                copy.write_row(record)
        with cursor.copy("copy neighbors(seed,candidate,weight) from stdin") as copy:
            for seed, row in zip(ids, graph):
                for column in np.flatnonzero(row):
                    copy.write_row((seed, ids[column], float(row[column])))
        cursor.execute("analyze neighbors")
        cursor.execute("analyze movie_stats")
    return int(np.count_nonzero(graph))


if __name__ == "__main__":
    print(f"Published {publish(load())} recommendation edges")
