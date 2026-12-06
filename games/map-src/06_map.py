"""3D map (UMAP of the embeddings) of the known games plus the invented ones -> map.html.
The 3D layout is for looking at only; every distance shown is from the full space."""
import json
from pathlib import Path

import numpy as np
import umap

from embed import embed

here = Path(__file__).resolve().parent
games = json.loads((here / "data/games.json").read_text())
X = np.load(here / "data/embeddings.npy")
loop = json.loads((here / "data/loop.json").read_text())

finals = {}
for L in loop["lineages"]:
    seed, end = L["history"][0], L["history"][-1]
    if end["name"] not in finals or end["nn_dist"] > finals[end["name"]]["nn_dist"]:
        finals[end["name"]] = {**end, "seed": seed}
finals = sorted(finals.values(), key=lambda c: -c["nn_dist"])

reducer = umap.UMAP(n_components=3, n_neighbors=20, min_dist=0.25, metric="cosine", random_state=3).fit(X)
P = reducer.embedding_
FV = embed([c["rules"] for c in finals])
F = reducer.transform(FV)
Sd = reducer.transform(embed([c["seed"]["rules"] for c in finals]))

# each axis is stretched to fill the view; the layout is only for looking at
allp = np.vstack([P, F, Sd])
centre = (allp.max(0) + allp.min(0)) / 2
scale = np.abs(allp - centre).max(0)
norm = lambda A: ((A - centre) / scale).round(4).tolist()
P, F, Sd = norm(P), norm(F), norm(Sd)

S = X @ X.T
np.fill_diagonal(S, -1)


def nearest(sims):
    return [[int(j), round(float(1 - sims[j]), 3)] for j in np.argsort(-sims)[:5]]


FAMILIES = [
    {"key": "sow", "label": "Sowing", "color": "#f2a541"},
    {"key": "space", "label": "Placement", "color": "#4cc9f0"},
    {"key": "war", "label": "Capture", "color": "#f25f5c"},
    {"key": "hunt", "label": "Hunt", "color": "#7bd389"},
    {"key": "race", "label": "Race", "color": "#b388eb"},
]
data = {
    "families": FAMILIES,
    # includes Ludii's description and rules text (CC BY-NC-ND 4.0): keep this page local
    "games": [{"n": g["name"], "f": g["category"].split("/")[0], "c": g["category"], "d": g["description"] or "", "r": g["rules"], "y": g["date"] or "", "p": P[i], "nn": nearest(S[i])} for i, g in enumerate(games)],
    "invented": [
        {"name": c["name"], "seed": c["seed"]["name"], "p": F[k], "sp": Sd[k], "dist": c["nn_dist"], "pct": c["percentile"], "rules": c["rules"], "nn": nearest(FV[k] @ X.T)}
        for k, c in enumerate(finals)
    ],
}
html = (here / "map_template.html").read_text().replace("__DATA__", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
(here.parent / "map.html").write_text(html)
print("wrote map.html:", len(games), "games,", len(finals), "invented")
