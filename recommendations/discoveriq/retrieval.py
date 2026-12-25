"""One immutable search snapshot per catalog version, with bounded neighbor retrieval."""
import threading

import faiss
import numpy as np

from .data import connect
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
        faiss.omp_set_num_threads(4)
        self.graph = faiss.IndexHNSWFlat(384, 16, faiss.METRIC_INNER_PRODUCT)
        self.graph.hnsw.efConstruction = 60
        self.graph.hnsw.efSearch = 160
        self.graph.add(self.matrix)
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
            scores, indices = self.graph.search(self.matrix[pos:pos+1], 31)
            with connect() as db, db.cursor() as cur:
                cur.execute("delete from content_neighbors where seed=%s",(seed,))
                with cur.copy("copy content_neighbors from stdin") as copy:
                    for j, score in zip(indices[0], scores[0]):
                        if j >= 0 and j != pos and score > 0:
                            copy.write_row((seed, self.movies[j][0], min(float(score),1.0)))
            self.published.add(seed)

    def search(self, text, genre, page, size):
        vec = self.encoder.encode([text])
        if self.vector:
            with connect() as db:
                rows = db.execute("""
                    with shortlist as (
                        select movie_id, embedding <=> %s::vector as distance
                        from movie_vectors order by distance limit 800
                    ), candidates as (
                        select movie_id,distance from shortlist union all
                        select id,-1 from catalog where strpos(lower(title),lower(%s))>0
                    )
                    select id,title,genres from catalog c join (
                      select movie_id,min(distance) d from candidates group by movie_id
                    ) v on v.movie_id=c.id where (%s='' or %s=any(c.genres))
                    order by d,id limit 120
                    """, (str(vec[0].tolist()),text,genre,genre)).fetchall()
        else:
            literal = [i for i,m in enumerate(self.movies)
                       if text.casefold() in m[1].casefold() and (not genre or genre in m[2])]
            if genre:
                scores = self.matrix @ vec[0]
                valid = np.array([i for i,m in enumerate(self.movies) if genre in m[2]],dtype=int)
                nearest = valid[np.argsort(-scores[valid], kind="stable")[:120]]
            else:
                nearest = self.graph.search(vec, min(len(self.movies), 120))[1][0]
            ordered = dict.fromkeys(literal + [int(i) for i in nearest if i>=0])
            rows = [self.movies[i] for i in list(ordered)[:120]]
        return dict(total=len(rows), page=page, size=size, items=[
            dict(id=i, title=t, genres=g) for i,t,g in rows[page*size:(page+1)*size]
        ])
