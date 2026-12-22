import os
import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch

from discoveriq.data import connect
from discoveriq.releases import backfill, install


class ReleasesTest(unittest.TestCase):
    def test_backfill_skips_conflicts_and_preserves_charts(self):
        self.assertEqual(os.environ["POSTGRES_DB"], "discoveriq_test")
        with connect() as db, patch("discoveriq.releases.connect", return_value=nullcontext(db)):
            db.execute("insert into movies values (1,'A'),(2,'B')")
            db.execute("""insert into movie_identities(movie_id,catalog_title,tmdb_id,imdb_id,method)
                          values(1,'A',11,'tt11','imdb'),(2,'B',12,'tt12','imdb')""")
            db.execute("insert into charts values ('now',1,1)")
            provider = Mock()
            provider.fetch.side_effect = lambda path: dict(
                id=int(path.split("/")[-1]), imdb_id="tt11", original_language="en",
                origin_country=["CA"], vote_average=6, vote_count=2, overview="fixture")
            self.assertEqual(backfill(provider), 1)
            self.assertEqual(backfill(provider), 0)
            self.assertEqual(provider.fetch.call_count, 3)
            self.assertEqual(db.execute("""select movie_id,shelf,language from charts
                                           join release_info using(movie_id)""").fetchall(), [(1, "now", "en")])
            db.rollback()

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
