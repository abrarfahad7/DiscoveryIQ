"""One immutable search snapshot per catalog version, with bounded neighbor retrieval."""
import threading

import faiss
import numpy as np

from .data import connect
from .hybrid import Hybrid
from .rerank import Reranker
from .embeddings import corpus, vectors


class Index:
    def __init__(self, encoder, persistent=False):
        self.encoder = encoder
        records = corpus()
        self.movies = [r[:3] for r in records]
        if not records:
            raise ValueError("Import movies before starting semantic search")
        self.positions = {m[0]: i for i, m in enumerate(self.movies)}
        self.matrix = vectors(records, encoder) if persistent else encoder.encode(
            [f"{title}. A {', '.join(genres)} movie." for _, title, genres in self.movies])
        with connect() as db:
            self.vector = db.execute("select to_regclass('movie_vectors') is not null").fetchone()[0]
        if not self.vector:
            faiss.omp_set_num_threads(4)
            self.graph = faiss.IndexHNSWFlat(384, 16, faiss.METRIC_INNER_PRODUCT)
            self.graph.hnsw.efConstruction = 60
            self.graph.hnsw.efSearch = 160
            self.graph.add(self.matrix)
        self.hybrid = Hybrid(self, records, Reranker() if persistent else None)
        self.lock = threading.Lock()
        self.published = set()
        if self.vector:
            self.publish_vectors()
        if persistent:
            self.feedback()

    def publish_vectors(self):
        with connect() as db, db.cursor() as cur:
            cur.execute("select pg_advisory_xact_lock(60403885)")
            cur.execute("delete from movie_vectors")
            with cur.copy("copy movie_vectors(movie_id,embedding) from stdin") as copy:
                for movie, vec in zip(self.movies, self.matrix):
                    copy.write_row((movie[0], str(vec.tolist())))

    def feedback(self):
        with connect() as db:
            seeds = db.execute("""
                select movie_id from preferences join users on user_id=id where demo and (liked or dismissed)
                union select movie_id from ratings join users on user_id=id where demo
            """).fetchall()
        for seed, in seeds:
            self.neighbors(seed)

    def neighbors(self, seed):
        if seed not in self.positions:
            return
        with self.lock:
            if seed in self.published:
                return
            pos = self.positions[seed]
            with connect() as db, db.cursor() as cur:
                if self.vector:
                    cur.execute("""
                        select movie_id,1-(embedding <=> %s::vector) as score from movie_vectors
                        where movie_id<>%s order by embedding <=> %s::vector limit 30
                    """,(str(self.matrix[pos].tolist()),seed,str(self.matrix[pos].tolist())))
                    candidates = cur.fetchall()
                else:
                    scores, indices = self.graph.search(self.matrix[pos:pos+1], 31)
                    candidates = [(self.movies[j][0], score) for j,score in zip(indices[0],scores[0])
                                  if j>=0 and j!=pos][:30]
                cur.execute("delete from content_neighbors where seed=%s",(seed,))
                with cur.copy("copy content_neighbors from stdin") as copy:
                    for mid,score in candidates:
                        if score > 0:
                            copy.write_row((seed,mid,min(float(score),1.0)))
            self.published.add(seed)

    def search(self, text, genre, page, size, kind=""):
        order, _ = self.hybrid.rank(text,genre,kind)
        rows = [self.movies[i] for i in order[page*size:(page+1)*size]]
        return dict(total=len(order),page=page,size=size,items=[
            dict(id=i,title=t,genres=g,kind="tv" if i>=1500000000 else "movie") for i,t,g in rows
        ])
