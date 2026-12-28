import hashlib
from pathlib import Path

import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

REV = "ea104dacec62c0de699686887e3f920caeb4f3e3"
CACHE = Path.home() / "Library/Caches/flint-panel" / REV


def artifact(file, digest):
    p = CACHE / Path(file).name
    if not p.exists():
        raise FileNotFoundError(p)
    if hashlib.sha256(p.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected digest for {p}")
    return str(p)


class Encoder:
    def __init__(self):
        self.tok = Tokenizer.from_file(
            artifact(
                "tokenizer.json",
                "d241a60d5e8f04cc1b2b3e9ef7a4921b27bf526d9f6050ab90f9267a1f9e5c66",
            )
        )
        self.tok.enable_truncation(512)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 3
        self.model = ort.InferenceSession(
            artifact(
                "onnx/model_quantized.onnx",
                "6c9c6101a956d62dfb5e7190c538226c0c5bb9cb27b651234b6df063ee7dbfe4",
            ),
            opts,
            providers=["CPUExecutionProvider"],
        )

    def encode(self, txt):
        ids = np.asarray([self.tok.encode(txt).ids], dtype=np.int64)
        v = self.model.run(
            None,
            dict(
                input_ids=ids,
                attention_mask=np.ones_like(ids),
                token_type_ids=np.zeros_like(ids),
            ),
        )[0][0, 0]
        return v / np.linalg.norm(v)
