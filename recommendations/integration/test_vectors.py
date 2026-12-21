import os
import unittest
import uuid
from unittest.mock import patch

import numpy as np
from psycopg import sql

from discoveriq.data import connect
from discoveriq.semantic import Index


class SyntheticEncoder:
    def encode(self, texts):
        result = np.zeros((len(texts), 384), dtype=np.float32)
        for i, text in enumerate(texts):
            result[i, int("Drama" in text or "serious" in text)] = 1
        return result


class RetrievalTest(unittest.TestCase):
    def test_exact_vector_ranking_genre_and_literal_priority(self):
        self.assertEqual(os.getenv("POSTGRES_DB"), "discoveriq_test")
        schema = "vector_test_" + uuid.uuid4().hex
        namespace = sql.Identifier(schema)
        with connect() as db:
            db.autocommit = True
            db.execute(sql.SQL("create schema {}").format(namespace))
            try:
                db.execute(sql.SQL("set search_path to {},public").format(namespace))
                db.execute("""
                    create table catalog as select * from public.catalog with no data;
                    create table content_neighbors as select * from public.content_neighbors with no data;
                    insert into catalog values (1,'Sky',array['Comedy']), (2,'Sea',array['Drama'])
                """)
                vector = db.execute("select to_regclass('public.movie_vectors') is not null").fetchone()[0]
                if os.getenv("REQUIRE_PGVECTOR"):
                    self.assertTrue(vector)
                if vector:
                    db.execute("create table movie_vectors as select * from public.movie_vectors with no data")
                with patch.dict(os.environ, PGOPTIONS=f"-c search_path={schema},public"):
                    index = Index(SyntheticEncoder())
                    self.assertEqual(index.search("serious", "", 0, 1)["items"][0]["id"], 2)
                    self.assertEqual(index.search("Sea", "", 0, 1)["items"][0]["id"], 2)
                    self.assertEqual(index.search("serious", "Comedy", 0, 2)["total"], 1)
            finally:
                db.execute(sql.SQL("drop schema {} cascade").format(namespace))
