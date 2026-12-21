from collections import defaultdict
from datetime import UTC, datetime

import numpy as np

from .model import MODELS, Ranker


def split(events):
    """Input ordered by timestamp. Move tied boundary events into the later fold."""
    times = events[:, 3]
    if len(times) < 3 or np.any(np.diff(times) < 0):
        raise ValueError("Expected chronological ratings")
    a, b = np.searchsorted(times, times[[len(times) * 8 // 10, len(times) * 9 // 10]])
    if not 0 < a < b < len(times):
        raise ValueError("Insufficient distinct timestamps for chronological split")
    return events[:a], events[a:b], events[b:]


def metrics(predictions, relevant, k):
    hits = np.array([movie in relevant for movie in predictions], dtype=float)
    discounts = 1 / np.log2(np.arange(2, k + 2))
    dcg = hits @ discounts[:len(hits)]
    ideal = discounts[:min(k, len(relevant))].sum()
    return hits.sum() / k, hits.sum() / len(relevant), dcg / ideal


def benchmark(ranker, held_out, k):
    truth = defaultdict(set)
    for user, movie, score, _ in held_out:
        if score >= 4:
            truth[user].add(movie)
    if not truth:
        raise ValueError("No relevant ratings in evaluation window")

    def summarize(rows):
        if not rows:
            return {"users": 0}
        means = np.mean([row[0] for row in rows], axis=0)
        unique = {movie for _, predictions in rows for movie in predictions}
        return dict(users=len(rows), precision=float(means[0]), recall=float(means[1]),
                    ndcg=float(means[2]), coverage=len(unique) / len(ranker.counts))

    results = {}
    for model in MODELS:
        warm, cold = [], []
        fallback = ranker.recommend(None, model, k)
        for user, relevant in truth.items():
            known = user in ranker.index
            predictions = ranker.recommend(user, model, k) if known else fallback
            group = warm if known else cold
            group.append((metrics(predictions, relevant, k), predictions))
        results[model] = dict(all=summarize(warm + cold), warm=summarize(warm),
                              cold=summarize(cold))
    return results


def evaluate(snapshot, k):
    train, validation, test = split(snapshot.events)
    scores = benchmark(Ranker(snapshot.features, train), validation, k)
    winner = max(MODELS, key=lambda name: scores[name]["all"]["ndcg"])
    # Freeze selection before refitting. Report all predeclared comparators.
    final = benchmark(Ranker(snapshot.features, np.vstack((train, validation))), test, k)

    def start(events):
        return datetime.fromtimestamp(int(events[0, 3]) / 1e6, UTC).isoformat()

    return {
        "k": k, "movies": len(snapshot.movie_ids),
        "rows": dict(train=len(train), validation=len(validation), test=len(test)),
        "validation_start": start(validation), "test_start": start(test),
        "selected_by_validation_ndcg": winner, "validation": scores, "test": final,
    }
