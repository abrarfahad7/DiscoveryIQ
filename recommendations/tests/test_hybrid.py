from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import numpy as np

from discoveriq.hybrid import Hybrid, Topics, infer_kind
from discoveriq.assistant import answer


class Encoder:
    def encode(self, texts):
        return np.array([[0, 1] if "ocean" in t else [1, 0] for t in texts],dtype=np.float32)


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.encoder = Encoder()
        self.records = [
            (1, "Station (2019)", ["Drama"], "Platform", "A conductor takes a train"),
            (1500000001, "Journey (2025)", ["Drama"], None, "A shuttle lands on a distant planet"),
            (1500000002, "Flight (2021)", ["Comedy"], None, "Two pilots learn to fly"),
        ]

    def engine(self, tags=(), reranker=None):
        index = SimpleNamespace(encoder=self.encoder, movies=[m[:3] for m in self.records],
            positions={m[0]:i for i,m in enumerate(self.records)},
            matrix=np.array([[0.9,0.1],[0.8,0.2],[0.85,0.15]],dtype=np.float32))
        with patch.object(Hybrid,"refresh"):
            engine = Hybrid(index,self.records,reranker)
        engine.topics = Topics(self.encoder,tags,False)
        engine.ratings = np.array([7.5,8.1,-1])
        index.hybrid = engine
        return engine

    def test_related_tags_depend_on_similarity(self):
        topics = Topics(self.encoder,[(1,["space voyage"]), (2,["deep ocean"])],False)
        words, scores = topics.expand(np.array([1.0,0.0]))
        self.assertEqual(words, ["space voyage"])
        self.assertEqual(scores,{1:1})
        self.assertEqual(topics.expand(np.zeros(2)),([],{}))

    @patch("discoveriq.hybrid.plot_words",return_value={})
    def test_contextual_tags_and_format_before_truncation(self, lexical):
        engine = self.engine([(1500000001,["space voyage"])])
        order, terms = engine.rank("interstellar exploration")
        self.assertEqual(order[0],1)
        self.assertEqual(terms,["space voyage"])
        self.assertEqual(engine.rank("interstellar exploration",kind="movie")[0],[0])
        self.assertEqual(engine.rank("interstellar exploration",kind="tv",minimum=8)[0],[1])
        self.assertEqual(infer_kind("find TV shows about flying",""),"tv")
        self.assertEqual(infer_kind("movies in space","tv"),"tv")
        self.assertEqual(engine.rank("Platform")[0][0],0)

    @patch("discoveriq.hybrid.plot_words",return_value={1500000001:1.0})
    def test_lexical_matches_and_cache(self, lexical):
        engine=self.engine()
        for _ in range(2):
            self.assertEqual(engine.rank("shuttle")[0][0],1)
        lexical.assert_called_once_with("shuttle")

    @patch("discoveriq.hybrid.plot_words",return_value={})
    def test_rerank_and_constraints(self, lexical):
        scorer=Mock()
        scorer.score.side_effect=lambda query, docs: np.array([6 if "shuttle" in d else -6 for d in docs])
        engine=self.engine(reranker=scorer)
        self.assertEqual(engine.rank("pilots")[0][0],1)
        scorer.score.assert_called_once()
        with patch.dict("os.environ",LOCAL_CHAT="0"):
            out=answer(engine.index,"pilots after 2020 above 7","tv")
            self.assertEqual([m["title"] for m in out["items"]],["Journey (2025)"])
            self.assertEqual(answer(engine.index,"pilots before 1900")["items"],[])
