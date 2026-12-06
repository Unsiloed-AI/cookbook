"""Find sparse regions between known games.

Works in a 20-dim PCA of the embeddings (not 3D). A candidate gap is the midpoint
of two games; its emptiness is the distance from that midpoint to the nearest
real game. Writes data/gaps.json with the emptiest, mutually distinct gaps and
the games around each one.
"""
import json
from pathlib import Path

import numpy as np
from sklearn.decomposition import PCA

here = Path(__file__).resolve().parent
games = json.loads((here / "data/games.json").read_text())
X = np.load(here / "data/embeddings.npy")
names = [g["name"] for g in games]
fam = [g["category"].split("/")[0] + "/" + (g["category"].split("/") + [""])[1] for g in games]

# sanity: neighbours in the full space
S = X @ X.T
np.fill_diagonal(S, -1)
nn_full = 1 - S.max(1)
print("full-space NN cosine distance: median %.3f  p90 %.3f  max %.3f" % (np.median(nn_full), np.percentile(nn_full, 90), nn_full.max()))
for probe in ["Hex", "Chess", "Nine Men's Morris", "Oware", "Backgammon"]:
    if probe in names:
        i = names.index(probe)
        print(" ", probe, "->", [names[j] for j in np.argsort(-S[i])[:4]])
same = np.mean([fam[i] == fam[int(np.argmax(S[i]))] for i in range(len(games))])
print("nearest neighbour shares Ludii family: %.0f%%" % (100 * same))
print("most isolated existing games:", [names[i] for i in np.argsort(-nn_full)[:8]])

pca = PCA(n_components=20, random_state=0).fit(X)
P = pca.transform(X)
print("PCA-20 explained variance: %.0f%%" % (100 * pca.explained_variance_ratio_.sum()))


def dists(A, B):
    return np.sqrt(np.maximum((A * A).sum(1)[:, None] + (B * B).sum(1)[None] - 2 * A @ B.T, 0))


D = dists(P, P)
np.fill_diagonal(D, np.inf)
nn = D.min(1)
print("PCA NN distance: median %.3f  p90 %.3f" % (np.median(nn), np.percentile(nn, 90)))

n = len(P)
best = []
for i in range(n):
    mids = (P[i] + P[i + 1 :]) / 2
    if not len(mids):
        continue
    d = dists(mids, P).min(1)
    for k in np.argsort(-d)[:3]:
        best.append((float(d[k]), i, i + 1 + int(k)))
best.sort(reverse=True)

picked, centres = [], []
for d, i, j in best:
    c = (P[i] + P[j]) / 2
    if fam[i] == fam[j]:
        continue
    if any(np.linalg.norm(c - c2) < 2.0 * np.median(nn) for c2 in centres):
        continue
    if any(len({i, j} & {g["a_idx"], g["b_idx"]}) for g in picked):
        continue
    ring = np.argsort(np.linalg.norm(P - c, axis=1))[:6]
    picked.append(
        {
            "emptiness": d,
            "emptiness_vs_median_nn": d / float(np.median(nn)),
            "a_idx": i,
            "b_idx": j,
            "a": names[i],
            "b": names[j],
            "families": [fam[i], fam[j]],
            "ring": [names[r] for r in ring],
            "ring_idx": [int(r) for r in ring],
            "centre": c.tolist(),
        }
    )
    centres.append(c)
    if len(picked) == 12:
        break

for g in picked:
    print("%.2fx  %s (%s)  x  %s (%s)\n       ring: %s" % (g["emptiness_vs_median_nn"], g["a"], g["families"][0], g["b"], g["families"][1], ", ".join(g["ring"])))

np.save(here / "data/pca20.npy", P)
(here / "data/gaps.json").write_text(json.dumps({"median_nn": float(np.median(nn)), "gaps": picked}, indent=1))
