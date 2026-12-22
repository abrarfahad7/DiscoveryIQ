from functools import cached_property

import numpy as np

MODELS = ("popularity", "bayesian", "genre", "item_cf", "hybrid")


def unit(rows):
    norm = np.linalg.norm(rows, axis=1, keepdims=True)
    return rows / np.where(norm == 0, 1, norm)


class Ranker:
    """Movie columns must be in ascending source ID order for stable ties."""

    def __init__(self, features, events):
        self.genres = unit(features)
        users, rows = np.unique(events[:, 0], return_inverse=True)
        self.index = dict(zip(users, range(len(users))))
        self.ratings = np.zeros((len(users), len(features)), dtype=np.float32)
        self.ratings[rows, events[:, 1]] = events[:, 2]
        self.counts = np.count_nonzero(self.ratings, axis=0)
        prior = 50
        mean = events[:, 2].mean()
        self.bayesian = (self.ratings.sum(axis=0) + prior * mean) / (self.counts + prior)

    @cached_property
    def similarity(self):
        # Binary positive feedback. Shrink cosine by the number of shared fans.
        likes = (self.ratings >= 4).astype(np.float32)
        shared = likes.T @ likes
        scale = np.sqrt(np.maximum(shared.diagonal(), 1))
        similarity = (shared / scale[:, None] / scale) * (shared / (shared + 10))
        np.fill_diagonal(similarity, 0)
        return similarity

    def history(self, user):
        if user in self.index:
            return self.ratings[self.index[user]]
        return np.zeros(len(self.counts), dtype=np.float32)

    def top(self, scores, excluded, k):
        candidates = np.flatnonzero(~excluded)
        # Stable secondary popularity order, then ascending movie ID.
        order = np.lexsort((-self.counts[candidates], -scores[candidates]))
        return candidates[order[:k]]

    def recommend(self, user, model, k):
        history = self.history(user)
        if model == "popularity":
            scores = self.counts
        elif model == "bayesian":
            scores = self.bayesian
        elif model == "genre":
            weights = np.where(history > 0, history - 3, 0)
            profile = weights @ self.genres
            scores = self.genres @ unit(profile[None, :])[0]
        elif model == "hybrid":
            positives = history >= 4
            negatives = (history > 0) & (history <= 2)
            scores = self.similarity[positives].sum(axis=0) - 0.4 * self.similarity[negatives].sum(axis=0)
            scores += 0.15 * (self.genres @ self.genres[positives].sum(axis=0))
        elif model == "item_cf":
            scores = self.similarity[history >= 4].sum(axis=0)
        else:
            raise ValueError("Unknown ranker")
        return self.top(scores, history > 0, k)

    def similar(self, column, k):
        scores = self.similarity[column]
        if not scores.any():
            scores = self.genres @ self.genres[column]
        excluded = (scores <= 0)
        excluded[column] = True
        return self.top(scores, excluded, k)
