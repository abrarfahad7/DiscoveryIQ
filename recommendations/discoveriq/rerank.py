"""Local cross-encoder: score the query and each candidate together."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

BASE = "https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2/resolve/a09144355adeed5f58c8ed011d209bf8ee5a1fec/"


def artifact(name, remote, digest):
    path = Path("data/reranker") / name
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urlopen(BASE+remote, timeout=90) as response:
            data = response.read(25_000_000)
        if sha256(data).hexdigest() != digest:
            raise ValueError("Invalid cross-encoder download")
        path.write_bytes(data)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Cross-encoder file failed validation: {name}")
    return str(path)


class Reranker:
    def __init__(self):
        self.tokens = Tokenizer.from_file(artifact("tokenizer.json", "tokenizer.json",
            "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66"))
        self.tokens.enable_padding()
        self.tokens.enable_truncation(max_length=256)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        self.model = ort.InferenceSession(artifact("model.onnx", "onnx/model_quantized.onnx",
            "e9d8ebf845c413e981c175bfe49a3bfa9b3dcce2a3ba54875ee5df5a58639fbe"),
            sess_options=options, providers=["CPUExecutionProvider"])

    def score(self, query, documents):
        values = []
        for start in range(0,len(documents),8):
            batch = self.tokens.encode_batch([(query,doc) for doc in documents[start:start+8]])
            inputs = {"input_ids": np.asarray([b.ids for b in batch], dtype=np.int64),
                      "attention_mask": np.asarray([b.attention_mask for b in batch], dtype=np.int64),
                      "token_type_ids": np.asarray([b.type_ids for b in batch], dtype=np.int64)}
            values.extend(self.model.run(None,inputs)[0].reshape(-1))
        return np.array(values)
