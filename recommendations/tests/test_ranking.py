import math
import unittest

import numpy as np

from discoveriq.data import Snapshot
from discoveriq.evaluate import benchmark, evaluate, metrics, split
from discoveriq.model import MODELS, Ranker


class RankingTests(unittest.TestCase):
    def setUp(self):
        self.features = np.array([[1, 0], [0, 1], [1, 0], [0, 1], [1, 0]], dtype=float)
        self.events = np.array([
            [1, 0, 5, 1], [1, 1, 1, 2], [2, 0, 4, 3], [2, 3, 4, 4],
            [3, 1, 4, 5], [3, 2, 5, 6], [4, 1, 5, 7], [4, 2, 4, 8],
        ])
        self.ranker = Ranker(self.features, self.events)

    def test_all_models_exclude_even_disliked_items(self):
        for model in MODELS:
            with self.subTest(model=model):
                picks = self.ranker.recommend(1, model, 10)
                self.assertEqual(sorted(picks), [2, 3, 4])

    def test_genre_can_recommend_an_unrated_item(self):
        self.assertEqual(self.ranker.recommend(1, "genre", 2).tolist(), [2, 4])

    def test_collaborative_beats_more_popular_unrelated_item(self):
        self.assertEqual(self.ranker.recommend(1, "item_cf", 1).tolist(), [3])
        self.assertAlmostEqual(self.ranker.similarity[0, 3], 1 / math.sqrt(2) / 11)
        self.assertEqual(self.ranker.similarity[0, 1], 0)

    def test_similarity_and_genre_fallback_exclude_self(self):
        self.assertEqual(self.ranker.similar(0, 3).tolist(), [3])
        self.assertEqual(self.ranker.similar(4, 3).tolist(), [0, 2])

    def test_popularity_fallback_and_stable_ties(self):
        for model in ("popularity", "item_cf", "genre"):
            self.assertEqual(self.ranker.recommend(999, model, 3).tolist(), [1, 0, 2])

    def test_bayesian_prior_from_training_only(self):
        mean = self.events[:, 2].mean()
        self.assertAlmostEqual(self.ranker.bayesian[0], (9 + 50 * mean) / 52)
        self.assertAlmostEqual(self.ranker.bayesian[4], mean)

    def test_cohorts_exclude_users_without_positives(self):
        held = np.array([[1, 3, 5, 9], [5, 1, 4, 10], [6, 1, 2, 11]])
        report = benchmark(self.ranker, held, 1)["item_cf"]
        self.assertEqual(report["warm"]["users"], 1)
        self.assertEqual(report["cold"]["users"], 1)
        self.assertEqual(report["all"]["coverage"], 2 / 5)
        self.assertEqual(report["all"]["precision"], 1)

    def test_selection_does_not_see_test_labels(self):
        def run(movie):
            events = np.vstack([self.events, [1, 3, 5, 9], [1, movie, 4, 10]])
            return evaluate(Snapshot(np.arange(5), [], self.features, events), 1)

        a, b = run(2), run(4)
        self.assertEqual(a["selected_by_validation_ndcg"], "item_cf")
        self.assertEqual(a["validation"], b["validation"])
        self.assertNotEqual(a["test"], b["test"])


class EvaluationTests(unittest.TestCase):
    def test_time_ties_never_cross_windows(self):
        events = np.zeros((20, 4), dtype=int)
        events[:, 3] = np.arange(20) // 3
        train, validation, test = split(events)
        self.assertEqual((len(train), len(validation), len(test)), (15, 3, 2))
        self.assertLess(train[-1, 3], validation[0, 3])
        self.assertLess(validation[-1, 3], test[0, 3])

    def test_rejects_empty_time_window(self):
        with self.assertRaises(ValueError):
            split(np.ones((10, 4)))

    def test_discount_and_short_list_denominator(self):
        precision, recall, ndcg = metrics([7, 3], {3, 6}, 4)
        self.assertEqual(precision, 0.25)
        self.assertEqual(recall, 0.5)
        self.assertAlmostEqual(ndcg, 1 / (math.log2(3) + 1))
