import os
import unittest

from discoveriq.data import connect
from discoveriq.releases import install


class ReleasesTest(unittest.TestCase):
    def test_repeat_preserves_ratings(self):
        self.assertEqual(os.environ["POSTGRES_DB"], "discoveriq_test")
        item = dict(id=1234, title="Example", release_date="2023-12-12",
                    genres=[dict(name="Example")], original_language="fr",
                    vote_average=7, vote_count=17, overview="")
        with connect() as db:
            install(db, [item], {"popular": {1234: 1}})
            db.execute("insert into ratings(user_id,movie_id,score) values(10001,1000001234,4)")
            install(db, [item], {"now": {1234: 2}})
            self.assertEqual(db.execute("select shelf,score from charts join ratings using(movie_id)").fetchall(),
                             [("now", 4)])
            db.rollback()
