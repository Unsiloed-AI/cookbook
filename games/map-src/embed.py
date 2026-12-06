"""Shared helper: embed texts locally with BAAI/bge-large-en-v1.5 (unit-normalised)."""
from functools import lru_cache

import numpy as np

MODEL = "BAAI/bge-large-en-v1.5"


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL)


def embed(texts):
    vecs = _model().encode(list(texts), batch_size=16, normalize_embeddings=True, show_progress_bar=False)
    return np.asarray(vecs, dtype=np.float32)


def n_tokens(texts):
    tok = _model().tokenizer
    return [len(tok(t)["input_ids"]) for t in texts]
