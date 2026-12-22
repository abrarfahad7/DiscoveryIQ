"""Loopback-only semantic retrieval. Never send catalog data to the model host."""
from contextlib import asynccontextmanager
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI, Query, Body
from .assistant import answer
from .remote import router
from tokenizers import Tokenizer

from .data import connect
from .model import unit

BASE = "https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/751bff37182d3f1213fa05d7196b954e230abad9/"
ROOT = Path("data/minilm")


def artifact(filename, remote, digest):
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / filename
    if not path.exists():
        with urlopen(BASE + remote, timeout=90) as response:
            content = response.read(32_000_000)
        if sha256(content).hexdigest() != digest:
            raise ValueError("Model download failed integrity check")
        path.write_bytes(content)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Replace corrupt model file {path}")
    return str(path)


class Encoder:
    def __init__(self):
        self.tokens = Tokenizer.from_file(artifact("tokenizer.json", "tokenizer.json",
            "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0"))
        self.tokens.enable_padding()
        self.tokens.enable_truncation(max_length=96)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 2
        self.session = ort.InferenceSession(artifact("model.onnx", "onnx/model_quantized.onnx",
            "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1"),
            sess_options=opts, providers=["CPUExecutionProvider"])

    def encode(self, texts):
        batch = self.tokens.encode_batch(texts)
        ids = np.asarray([t.ids for t in batch], dtype=np.int64)
        mask = np.asarray([t.attention_mask for t in batch], dtype=np.int64)
        hidden = self.session.run(None, {"input_ids": ids, "attention_mask": mask,
                                        "token_type_ids": np.zeros_like(ids)})[0]
        return unit((hidden * mask[:, :, None].astype(np.float32)).sum(axis=1))


class Index:
    def __init__(self, encoder):
        self.encoder = encoder
        with connect() as db:
            self.movies = db.execute("select id,title,genres from catalog order by id").fetchall()
            self.vector = db.execute("select to_regclass('movie_vectors') is not null").fetchone()[0]
        if not self.movies:
            raise ValueError("Import movies before starting semantic search")
        texts = [f"{title}. A {', '.join(genres)} movie." for _, title, genres in self.movies]
        self.matrix = np.vstack([encoder.encode(texts[i:i+32]) for i in range(0, len(texts), 32)])
        self.publish()

    def publish(self):
        with connect() as db, db.cursor() as cur:
            cur.execute("select pg_advisory_xact_lock(60403885)")
            if self.vector:
                cur.execute("delete from movie_vectors")
                with cur.copy("copy movie_vectors from stdin") as copy:
                    for movie, vec in zip(self.movies, self.matrix):
                        copy.write_row((movie[0], str(vec.tolist())))
            cur.execute("delete from content_neighbors")
            with cur.copy("copy content_neighbors from stdin") as copy:
                for i in range(0, len(self.movies), 128):
                    scores = self.matrix[i:i+128] @ self.matrix.T
                    for j, row in enumerate(scores, start=i):
                        row[j] = -1
                        for k in np.argsort(-row, kind="stable")[:30]:
                            if row[k] > 0:
                                copy.write_row((self.movies[j][0], self.movies[k][0], float(row[k])))

    def search(self, text, genre, page, size):
        vec = self.encoder.encode([text])[0]
        if self.vector:
            with connect() as db:
                rows = db.execute("""
                    select id,title,genres from catalog c join movie_vectors v on v.movie_id=c.id
                    where (%s='' or %s=any(c.genres))
                    order by (strpos(lower(title),lower(%s))>0) desc,
                             embedding <=> %s::vector,id limit 120
                    """, (genre, genre, text, str(vec.tolist()))).fetchall()
        else:
            scores = self.matrix @ vec
            valid = [i for i, m in enumerate(self.movies) if not genre or genre in m[2]]
            valid.sort(key=lambda i: (text.lower() not in self.movies[i][1].lower(), -scores[i]))
            rows = [self.movies[i] for i in valid[:120]]
        return dict(total=len(rows), page=page, size=size, items=[
            dict(id=i, title=t, genres=g) for i,t,g in rows[page*size:(page+1)*size]
        ])


@asynccontextmanager
async def lifespan(app):
    app.state.index = Index(Encoder())
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)


app.include_router(router)


@app.get("/search")
def search(title: str = Query(min_length=1, max_length=200), genre: str = Query("", max_length=64),
           page: int = Query(0, ge=0, le=1000000), size: int = Query(24, ge=1, le=100)):
    return app.state.index.search(title.strip(), genre, page, size)


@app.post("/assistant")
def assistant(text: str = Body(embed=True, min_length=1, max_length=600)):
    return answer(app.state.index, text)


@app.get("/health")
def health():
    return {"engine": "pgvector" if app.state.index.vector else "numpy"}
