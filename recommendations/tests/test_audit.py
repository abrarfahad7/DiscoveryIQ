import unittest

from discoveriq.audit import Provider, identity


class AuditTests(unittest.TestCase):
    def test_recovers_stale_source_by_external_id(self):
        class Fake(Provider):
            def fetch(self, path, **params):
                return {
                    "movie/10": {"id": 10, "imdb_id": "tt900"},
                    "find/tt123": {"movie_results": [{"id": 11}]},
                    "movie/11": {"id": 11, "title": "Translation", "imdb_id": "tt123",
                                 "release_date": "2001-02-03"},
                }[path]

        result = Fake(None).verify((8, "Original (2000)", {"imdbId": "123", "tmdbId": "10"}))
        self.assertIsNone(identity(result, {}))
        self.assertEqual(identity(result, {}, "Original (2001)"), (8, "Original (2000)", 11, "tt123", "imdb"))

    def test_review_guard_and_title_binding(self):
        row = dict(id=1, title="Example (1980)", date="2000-04-21", status="linked",
                   tmdb=21, imdb="tt789")
        self.assertIsNone(identity(row, {}))
        self.assertIsNone(identity(row, {"1": {"title": "Different", "tmdb": 40}}))
        self.assertEqual(identity(row, {"1": {"title": row["title"], "tmdb": 40}})[2], 40)
        row.update(status="review", date="1980-04-21")
        self.assertIsNone(identity(row, {}))
