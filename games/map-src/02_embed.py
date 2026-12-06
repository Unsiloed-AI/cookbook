"""Embed every game's rules text -> data/embeddings.npy (row order = games.json)."""
import json
from pathlib import Path

import numpy as np

from embed import embed, n_tokens

here = Path(__file__).resolve().parent
games = json.loads((here / "data/games.json").read_text())
texts = [g["rules"] for g in games]
toks = n_tokens(texts)
print("games over the 512-token window:", sum(t > 512 for t in toks), "of", len(toks))
vecs = embed(texts)
np.save(here / "data/embeddings.npy", vecs)
print(vecs.shape)
