import os
import unittest
import uuid
from unittest.mock import patch

import psycopg
from psycopg import sql

from discoveriq.data import load
from discoveriq.publish import publish


class SnapshotTest(unittest.TestCase):
    def test_noncontiguous_ids_demo_isolation_and_order(self):
        if os.environ.get("POSTGRES_DB") != "discoveriq_test":
            self.fail("Set POSTGRES_DB=discoveriq_test and run Maven verify first")
        schema = "rank_test_" + uuid.uuid4().hex
        with psycopg.connect(
            host="localhost", port=int(os.getenv("DB_PORT", "5432")),
            dbname="discoveriq_test", user=os.environ["POSTGRES_USER"],
            password=os.environ["POSTGRES_PASSWORD"], autocommit=True,
        ) as db:
            namespace = sql.Identifier(schema)
            db.execute(sql.SQL("create schema {}").format(namespace))
            try:
                db.execute(sql.SQL("set search_path to {}").format(namespace))
                db.execute("""
                    create table catalog as select * from public.catalog with no data;
                    create table users as select * from public.users with no data;
                    create table ratings as select * from public.ratings with no data;
                    create table neighbors as select * from public.neighbors with no data;
                    create table movie_stats as select * from public.movie_stats with no data;
                    insert into catalog values (99,'Sky',array['Drama']), (5,'Sea',array['Comedy']);
                    insert into users values (6,false), (7,true);
                    insert into ratings values
                        (6,5,2,to_timestamp(20)), (6,99,4,to_timestamp(10)),
                        (7,5,5,to_timestamp(30))
                """)
                with patch.dict(os.environ, PGOPTIONS=f"-c search_path={schema}"):
                    source = load()
                    demo = load(include_demo=True)
                self.assertEqual(source.movie_ids.tolist(), [5, 99])
                self.assertEqual(source.features.tolist(), [[1, 0], [0, 1]])
                self.assertEqual(source.events.tolist(), [
                    [6, 1, 4, 10000000], [6, 0, 2, 20000000],
                ])
                self.assertEqual(demo.events[-1].tolist(), [7, 0, 5, 30000000])
                db.execute("update ratings set score=4 where user_id=6")
                with patch.dict(os.environ, PGOPTIONS=f"-c search_path={schema}"):
                    self.assertEqual(publish(load()), 2)
                    self.assertEqual(publish(load()), 2)
                self.assertEqual(db.execute("select sum(votes) from movie_stats").fetchone()[0], 2)
                self.assertEqual(db.execute("select count(*) from neighbors").fetchone()[0], 2)
            finally:
                db.execute(sql.SQL("drop schema {} cascade").format(namespace))
