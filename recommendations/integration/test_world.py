import os
import unittest

from discoveriq.data import connect
from discoveriq.world import install_batch, normalize


class GlobalImportTest(unittest.TestCase):
    def test_replay_preserves_feedback_and_separates_media_types(self):
        self.assertEqual(os.environ["POSTGRES_DB"], "discoveriq_test")
        show = dict(id=12, name="Moon", original_name="달", first_air_date="2026-04-01",
                    genre_ids=[1], original_language="ko", origin_country=["KR"])
        rows = [normalize("tv", show, {1:"Drama"}),
                normalize("movie", dict(id=12,title="Sky",release_date="2001-05-01"), {})]
        self.assertIsNone(normalize("tv", dict(show, adult=True), {}))
        with connect() as db:
            install_batch(db, rows)
            db.execute("insert into ratings(user_id,movie_id,score) values(10001,1500000012,5)")
            db.execute("drop table incoming")
            install_batch(db, rows+rows)
            self.assertEqual(db.execute("select count(*) from movies").fetchone()[0], 2)
            self.assertEqual(db.execute("""select original_title,score from title_info
                join ratings using(movie_id)""").fetchall(), [("달", 5)])
            db.rollback()
