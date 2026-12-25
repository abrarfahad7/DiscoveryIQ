"""Local retrieval over literal titles, contextual tags, plot words, and semantic vectors."""
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
import re

import numpy as np

from .data import connect
from .embeddings import cached
from .model import unit


class Topics:
    def __init__(self, encoder, rows, persist):
        self.tags = dict(rows)
        self.postings = defaultdict(list)
        for mid, tags in self.tags.items():
            for tag in tags:
                self.postings[tag].append(mid)
        self.words = sorted(self.postings)
        if self.words:
            keys = [int.from_bytes(sha256(w.encode()).digest()[:8], "big", signed=True) for w in self.words]
            self.matrix = (cached(keys, self.words, encoder, "topics-v1.sqlite") if persist
                           else encoder.encode(self.words))

    def expand(self, vector):
        if not self.words:
            return [], {}
        similarity = self.matrix @ vector
        order = np.argsort(-similarity,kind="stable")[:8]
        best = float(similarity[order[0]])
        if best < 0.60:
            return [], {}
        # Expand only with close paraphrases. Slightly weaker related tags can
        # contribute evidence without being treated as synonyms in the query.
        phrases = []
        confidence = defaultdict(float)
        for i in order:
            weight = float(similarity[i])
            if weight < max(0.52, best-0.18):
                continue
            word = self.words[i]
            if weight >= best-0.055 and len(phrases)<2:
                phrases.append(word)
            for mid in self.postings[word]:
                confidence[mid] = min(1.0, confidence[mid]+weight)
        return phrases,confidence


def plot_words(text):
    words = list(dict.fromkeys(re.findall(r"[^\W_]{3,}",text.casefold())))[:30]
    if not words:
        return {}
    with connect() as db:
        rows = db.execute("""
            with q as (select websearch_to_tsquery('english',%s) as terms)
            select movie_id,ts_rank_cd(to_tsvector('english',coalesce(overview,'')),terms) as relevance
            from release_info cross join q
            where to_tsvector('english',coalesce(overview,'')) @@ terms
            order by relevance desc,movie_id limit 400
        """,(" OR ".join(words),)).fetchall()
    return {mid:float(score)/(float(score)+0.3) for mid,score in rows}


def infer_kind(text, explicit):
    if explicit:
        return explicit
    kinds = re.findall(r"\b(tv shows?|tv series|series|shows|movies?|films?)\b",text.lower())
    if not kinds:
        return ""
    return "movie" if kinds[-1].startswith(("movie","film")) else "tv"


class Hybrid:
    def __init__(self, index, records, reranker=None):
        self.index = index
        self.reranker = reranker
        self.overviews = {mid:overview or "" for mid,_,_,_,overview in records}
        self.original = {mid:title or "" for mid,_,_,title,_ in records}
        self.years = np.array([int(m[1]) if (m:=re.search(r"\((\d{4})\)$",t)) else 0
                               for _,t,_ in index.movies])
        self.tv = np.array([mid>=1500000000 for mid,_,_ in index.movies])
        self.genre_names = {g.lower():g for _,_,gs in index.movies for g in gs}
        self.refresh()
        # Keep a small per-snapshot cache so paging does not rerun the model.
        self.rank = lru_cache(maxsize=64)(self._rank)

    def refresh_if_changed(self):
        with connect() as db:
            stamp = db.execute("select max(fetched) from title_keywords").fetchone()[0]
        if stamp != self.stamp:
            self.refresh()

    def refresh(self):
        with connect() as db:
            stamp = db.execute("select max(fetched) from title_keywords").fetchone()[0]
            rows = db.execute("select movie_id,tags from title_keywords where cardinality(tags)>0").fetchall()
            scores = dict(db.execute("select movie_id,score from release_info where votes>0 and score is not null"))
        self.topics = Topics(self.index.encoder,rows,self.reranker is not None)
        self.ratings = np.array([scores.get(mid,-1) for mid,_,_ in self.index.movies])
        self.stamp = stamp
        if hasattr(self,"rank"):
            self.rank.cache_clear()

    def _rank(self, text, genre="", kind="", low=0, high=3000, minimum=None):
        text = text.strip().replace("\u2019", "'").replace("\u2018", "'")
        index, topics = self.index, self.topics
        allowed = np.ones(len(index.movies),dtype=bool)
        kind = infer_kind(text, kind)
        if kind:
            allowed &= self.tv if kind=="tv" else ~self.tv
        if genre:
            allowed &= np.array([genre in genres for _,_,genres in index.movies])
        if low or high<3000:
            allowed &= (self.years>=max(1,low)) & (self.years<=high)
        if minimum is not None:
            allowed &= self.ratings>=minimum
        if not allowed.any():
            return [],[]
        query = index.encoder.encode([text])[0]
        phrases, confidence = topics.expand(query)
        extra = [p for p in phrases if p not in text.casefold()]
        expanded = " ".join([text]+extra)
        if extra:
            other = index.encoder.encode([" ".join(extra)])[0]
            query = unit((query+0.45*other)[None,:])[0]
        # Exact local scores also cover lexical candidates outside a vector
        # shortlist and rare genres that would be lost by filtering after top-k.
        combined = index.matrix @ query
        lexical = plot_words(expanded)
        for source,weight in ((lexical,0.22),(confidence,0.38)):
            for mid,value in source.items():
                i = index.positions.get(mid)
                if i is not None:
                    combined[i] += weight*value
        literal = text.casefold().strip()
        for i,(mid,title,_) in enumerate(index.movies):
            if literal and (literal in title.casefold() or literal in self.original[mid].casefold()):
                combined[i] += 2.0
        eligible = np.flatnonzero(allowed)
        shortlist = eligible[np.argsort(-combined[eligible],kind="stable")[:120]]
        # The cross-encoder is English. Preserve multilingual similarity for other scripts.
        if self.reranker and re.search("[a-zA-Z]",text) and text.isascii():
            head = shortlist[:48]
            docs = []
            for i in head:
                mid,title,genres = index.movies[i]
                tags = ", ".join(topics.tags.get(mid,[])[:16])
                docs.append(f"{title}. {tags}. {self.overviews[mid]} {', '.join(genres)}")
            logits = self.reranker.score(expanded,docs)
            combined[head] += 0.50/(1+np.exp(-np.clip(logits,-20,20)))
            shortlist = shortlist[np.argsort(-combined[shortlist],kind="stable")]
        return shortlist.tolist(),extra
