import os
import unittest
from unittest.mock import patch
from contextlib import nullcontext
from discoveriq.remote import lookup
from discoveriq.hybrid import plot_words
from discoveriq.keywords import store

from discoveriq.data import connect
from discoveriq.world import install_batch, normalize


class GlobalImportTest(unittest.TestCase):
    def test_keyword_cache_and_full_plot_lexical_match(self):
        self.assertEqual(os.environ["POSTGRES_DB"], "discoveriq_test")
        with connect() as db, patch("discoveriq.hybrid.connect",return_value=nullcontext(db)):
            db.execute("insert into movies values(8,'Example')")
            db.execute("insert into release_info(movie_id,overview) values (8,%s)",
                       ("A strange discovery. "*25+"A hidden observatory appears.",))
            for key in ("keywords","results"):
                store(db,8,{key:[{"name":"Space Voyage"},{"name":"space voyage"}]})
            self.assertEqual(db.execute("select tags from title_keywords where movie_id=8").fetchone()[0],
                             ["space voyage"])
            self.assertIn(8,plot_words("observatory"))
            self.assertEqual(plot_words("unrelated"),{})
            db.rollback()

    def test_lookup(self):
        self.assertEqual(os.environ["POSTGRES_DB"], "discoveriq_test")
        with connect() as db, patch("discoveriq.remote.connect", return_value=nullcontext(db)), \
                patch("discoveriq.remote.provider") as provider, patch("discoveriq.remote.genre_map",return_value={}):
            provider.return_value.fetch.return_value = {"results":[
                dict(id=19, media_type="tv",name="Sky",first_air_date="2025-02-01"),
                dict(id=19, media_type="person",name="Sky")]}
            result = lookup("Sky")
            self.assertEqual([m["kind"] for m in result], ["tv"])
            self.assertEqual(result[0]["id"], 1500000019)
            db.rollback()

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
