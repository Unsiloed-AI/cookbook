"""Ask Claude for games that sit in each gap, then measure how far each one lands
from every known game.

Three arms:
  gap        - shown the games around one sparse region, asked for a game between them
  unguided   - asked for a new game with no map (baseline)
  paraphrase - existing games rewritten in the model's own words (measures how much
               distance comes from writing style alone)
"""
import json
import os
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import anthropic
import numpy as np

from embed import embed

here = Path(__file__).resolve().parent
if not os.environ.get("ANTHROPIC_API_KEY"):
    for line in (here.parent / ".env").read_text().splitlines():
        if line.startswith("ANTHROPIC_API_KEY="):
            os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip().strip("\"'")

MODEL = "claude-opus-5-5"
N_GAPS, PER_GAP, N_UNGUIDED, N_PARA = 8, 3, 8, 10
client = anthropic.Anthropic()

games = json.loads((here / "data/games.json").read_text())
X = np.load(here / "data/embeddings.npy")
gaps = json.loads((here / "data/gaps.json").read_text())["gaps"][:N_GAPS]

CONSTRAINTS = """Constraints for every game you invent:
- Two players, perfect information, no dice, no hidden pieces, no cards.
- Board no larger than 8x8 cells (or an equivalent small graph). Few piece types.
- It must be simple enough to implement as a computer engine in an afternoon.
- `rules` is the full rules: 80-200 words, plain English, mechanics only, no theme or
  backstory, written in the same register as the example rules. State the board, the
  starting position, what a move is, any capture, and how the game ends.
- `tweet_rules` is the same game in at most 280 characters.
- `name` is one or two words."""

GAME = {
    "type": "object",
    "properties": {
        "name": {"type": "string"},
        "rules": {"type": "string"},
        "tweet_rules": {"type": "string"},
        "idea": {"type": "string"},
    },
    "required": ["name", "rules", "tweet_rules", "idea"],
    "additionalProperties": False,
}


def schema(item):
    return {
        "type": "object",
        "properties": {"games": {"type": "array", "items": item}},
        "required": ["games"],
        "additionalProperties": False,
    }


def ask(prompt, item=GAME):
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=32000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": schema(item)}},
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason={msg.stop_reason}")
    return json.loads(next(b.text for b in msg.content if b.type == "text"))["games"]


def show(i):
    return f"### {games[i]['name']}\n{games[i]['rules']}"


def gap_prompt(g):
    ids = list(dict.fromkeys([g["a_idx"], g["b_idx"], *g["ring_idx"]]))
    return f"""Below are the rules of {len(ids)} existing two-player board games. On a map of
887 known games built from their rules, these games surround an empty region: no known
game sits between them. The first two are on opposite sides of the region.

{chr(10).join(show(i) for i in ids)}

Invent {PER_GAP} different games that would sit inside that empty region: each should
share real mechanical DNA with the games on both sides, without being a variant of any
one of them. A game that is one of these with a small twist does not count.
`idea` is one sentence on which mechanics it combines.

{CONSTRAINTS}"""


UNGUIDED = f"""Invent {N_UNGUIDED} new two-player abstract board games that, as far as you know,
do not already exist. Make them as different from known games, and from each other, as you can.
`idea` is one sentence on what makes it new.

{CONSTRAINTS}

Example of the register for `rules` (an existing game):
"Players take turns placing a piece of their colour at an empty cell, and win by connecting
their board sides with a chain of their pieces." """

random.seed(7)
para_ids = random.sample(range(len(games)), N_PARA)
PARA_ITEM = {
    "type": "object",
    "properties": {"name": {"type": "string"}, "rules": {"type": "string"}},
    "required": ["name", "rules"],
    "additionalProperties": False,
}
PARAPHRASE = f"""Rewrite the rules of each game below in your own words: same game, same
mechanics, nothing added or removed, 80-200 words, plain English. Keep each `name` unchanged.

{chr(10).join(show(i) for i in para_ids)}"""

with ThreadPoolExecutor(8) as pool:
    gap_futs = [pool.submit(ask, gap_prompt(g)) for g in gaps]
    un_fut = pool.submit(ask, UNGUIDED)
    para_fut = pool.submit(ask, PARAPHRASE, PARA_ITEM)
    cands = []
    for k, (g, f) in enumerate(zip(gaps, gap_futs)):
        for c in f.result():
            cands.append({**c, "arm": "gap", "gap": k, "between": [g["a"], g["b"]]})
    cands += [{**c, "arm": "unguided"} for c in un_fut.result()]
    paras = para_fut.result()

# --- score ---
S = X @ X.T
np.fill_diagonal(S, -1)
real_nn = 1 - S.max(1)

V = embed([c["rules"] for c in cands])
sims = V @ X.T
for c, s, v in zip(cands, sims, V):
    order = np.argsort(-s)[:3]
    c["nn_dist"] = float(1 - s[order[0]])
    c["percentile"] = float((real_nn < c["nn_dist"]).mean() * 100)
    c["nearest"] = [[games[j]["name"], round(float(1 - s[j]), 3)] for j in order]
    c["embedding"] = v.tolist()

name_to_idx = {g["name"]: i for i, g in enumerate(games)}
PV = embed([p["rules"] for p in paras])
style = [float(1 - PV[k] @ X[name_to_idx[p["name"]]]) for k, p in enumerate(paras) if p["name"] in name_to_idx]

(here / "data/candidates.json").write_text(json.dumps({"model": MODEL, "style_offset": style, "candidates": cands}, indent=1))

print("existing games, distance to nearest neighbour: median %.3f  p90 %.3f  max %.3f" % (np.median(real_nn), np.percentile(real_nn, 90), real_nn.max()))
print("paraphrase of an existing game -> its original: median %.3f  max %.3f  (n=%d)" % (np.median(style), max(style), len(style)))
for arm in ("gap", "unguided"):
    d = [c["nn_dist"] for c in cands if c["arm"] == arm]
    print("%-9s n=%2d  median %.3f  min %.3f  max %.3f" % (arm, len(d), np.median(d), min(d), max(d)))
print()
for c in sorted(cands, key=lambda c: -c["nn_dist"]):
    tag = "gap %d" % c["gap"] if c["arm"] == "gap" else "unguided"
    print("%.3f  p%3.0f  %-9s %-18s nearest: %s" % (c["nn_dist"], c["percentile"], tag, c["name"][:18], ", ".join("%s %.2f" % (n, d) for n, d in c["nearest"])))
