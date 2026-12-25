"""Loopback-only semantic retrieval. Never send catalog data to the model host."""
from contextlib import asynccontextmanager
import asyncio
import logging
from .retrieval import Index
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI, Query, Body
from typing import Literal
from .assistant import answer
from .remote import router
from . import sync
from tokenizers import Tokenizer

from .data import connect
from .model import unit

BASE = "https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/resolve/2c4055b12046f11709e9df2c122e59ffbdc2f900/"
ROOT = Path("data/multilingual")


def artifact(filename, remote, digest):
    ROOT.mkdir(parents=True, exist_ok=True)
    path = ROOT / filename
    if not path.exists():
        with urlopen(BASE + remote, timeout=90) as response:
            content = response.read(130_000_000)
        if sha256(content).hexdigest() != digest:
            raise ValueError("Model download failed integrity check")
        path.write_bytes(content)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Replace corrupt model file {path}")
    return str(path)


class Encoder:
    def __init__(self):
        self.tokens = Tokenizer.from_file(artifact("tokenizer.json", "tokenizer.json",
            "b60b6b43406a48bf3638526314f3d232d97058bc93472ff2de930d43686fa441"))
        self.tokens.enable_padding()
        self.tokens.enable_truncation(max_length=128)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 6
        self.session = ort.InferenceSession(artifact("model.onnx", "onnx/model_quantized.onnx",
            "66fc00f5f29afcaff34092e1bdd20008ca3918265a82fb9695a551e510cc4ebc"),
            sess_options=opts, providers=["CPUExecutionProvider"])

    def encode(self, texts):
        batch = self.tokens.encode_batch(texts)
        ids = np.asarray([t.ids for t in batch], dtype=np.int64)
        mask = np.asarray([t.attention_mask for t in batch], dtype=np.int64)
        hidden = self.session.run(None, {"input_ids": ids, "attention_mask": mask,
                                        "token_type_ids": np.zeros_like(ids)})[0]
        return unit((hidden * mask[:, :, None].astype(np.float32)).sum(axis=1))


def update(app):
    index = app.state.index
    with connect() as db:
        count = db.execute("select count(*) from movies").fetchone()[0]
    if count != len(index.movies):
        app.state.index = Index(index.encoder, persistent=True)
    else:
        index.feedback()
        index.hybrid.refresh_if_changed()


async def monitor(app):
    while True:
        await asyncio.sleep(30)
        try:
            await asyncio.to_thread(update, app)
        except Exception:
            logging.exception("Search index refresh failed")


@asynccontextmanager
async def lifespan(app):
    app.state.index = Index(Encoder(), persistent=True)
    task = asyncio.create_task(monitor(app))
    scheduler = asyncio.create_task(sync.scheduled())
    try:
        yield
    finally:
        task.cancel()
        scheduler.cancel()


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)


app.include_router(router)
app.include_router(sync.router)


@app.get("/search")
def search(title: str = Query(min_length=1, max_length=200), genre: str = Query("", max_length=64),
           kind: Literal["","movie","tv"] = "", page: int = Query(0, ge=0, le=1000000), size: int = Query(24, ge=1, le=100)):
    return app.state.index.search(title.strip(), genre, page, size, kind)


@app.post("/assistant")
def assistant(text: str = Body(min_length=1, max_length=600),
              kind: Literal["","movie","tv"] = Body("")):
    return answer(app.state.index, text, kind)


@app.put("/neighbors/{seed}")
def prepare(seed: int):
    app.state.index.neighbors(seed)
    return True


@app.get("/health")
def health():
    return {"engine": "pgvector" if app.state.index.vector else "faiss", "titles":len(app.state.index.movies)}
