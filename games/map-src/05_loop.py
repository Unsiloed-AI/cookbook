"""Hill-climb novelty. Each round Claude revises a game to move it further from known
games; the best child replaces the parent only if it is further out.

Two arms on the same seeds:
  map   - shown the 5 nearest known games (rules + distance) each round
  blind - told only to make the game more unlike existing games
"""
import json
import os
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
ROUNDS, CHILDREN = 4, 2
client = anthropic.Anthropic()

games = json.loads((here / "data/games.json").read_text())
X = np.load(here / "data/embeddings.npy")
prev = json.loads((here / "data/candidates.json").read_text())["candidates"]

S = X @ X.T
np.fill_diagonal(S, -1)
real_nn = 1 - S.max(1)

# seeds: first 4 unguided games + the first game from gaps 0-3 (not picked on score)
seeds = [c for c in prev if c["arm"] == "unguided"][:4]
seeds += [next(c for c in prev if c["arm"] == "gap" and c["gap"] == k) for k in range(4)]

CONSTRAINTS = """Constraints:
- Two players, perfect information, no dice, no hidden pieces, no cards.
- Board no larger than 8x8 cells (or an equivalent small graph). Few piece types.
- It must stay simple enough to implement as a computer engine in an afternoon, and it
  must still be a game someone would want to play: do not add complexity for its own sake.
- `rules`: the full rules, 80-200 words, plain English, mechanics only, no theme. State the
  board, the starting position, what a move is, any capture, and how the game ends.
- `tweet_rules`: the same game in at most 280 characters.
- `name`: one or two words. `idea`: one sentence on what changed and why."""

SCHEMA = {
    "type": "object",
    "properties": {
        "games": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {k: {"type": "string"} for k in ("name", "rules", "tweet_rules", "idea")},
                "required": ["name", "rules", "tweet_rules", "idea"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["games"],
    "additionalProperties": False,
}


def ask(prompt):
    with client.beta.messages.stream(
        model=MODEL,
        max_tokens=32000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={"effort": "high", "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        msg = stream.get_final_message()
    if msg.stop_reason != "end_turn":
        raise RuntimeError(f"stop_reason={msg.stop_reason}")
    return json.loads(next(b.text for b in msg.content if b.type == "text"))["games"][:CHILDREN]


def score(rules_list):
    V = embed(rules_list)
    out = []
    for s in V @ X.T:
        order = np.argsort(-s)[:5]
        d = float(1 - s[order[0]])
        out.append({"nn_dist": d, "percentile": float((real_nn < d).mean() * 100), "nearest_idx": [int(j) for j in order], "nearest": [[games[j]["name"], round(float(1 - s[j]), 3)] for j in order]})
    return out, V


def prompt(arm, cur):
    head = f"Here is a two-player board game you invented:\n\n### {cur['name']}\n{cur['rules']}\n\n"
    if arm == "map":
        near = "\n".join(f"### {games[j]['name']} (distance {d:.3f})\n{games[j]['rules']}" for j, (_, d) in zip(cur["nearest_idx"], cur["nearest"]))
        body = f"""On a map of 887 known games built from their rules, it sits at distance {cur['nn_dist']:.3f} from its
nearest neighbour (a typical known game is 0.077 from its nearest neighbour; the most isolated is 0.344).
These are the known games it is closest to:

{near}

Propose {CHILDREN} revised games that move further away from all of these, by changing what the game
fundamentally is (how pieces move, what a turn is, how you win), not by rewording it. Keep what is
distinctive about it; drop or replace whatever it shares with the games above."""
    else:
        body = f"""Propose {CHILDREN} revised games that are more unlike any existing board game, by changing what the game
fundamentally is (how pieces move, what a turn is, how you win), not by rewording it. Keep what is
distinctive about it; drop or replace whatever it shares with games that already exist."""
    return head + body + "\n\n" + CONSTRAINTS


sc, _ = score([s["rules"] for s in seeds])
lineages = []
for arm in ("map", "blind"):
    for k, (s, m) in enumerate(zip(seeds, sc)):
        cur = {"name": s["name"], "rules": s["rules"], "tweet_rules": s["tweet_rules"], "idea": s["idea"], **m}
        lineages.append({"arm": arm, "seed": k, "seed_arm": s["arm"], "history": [cur], "tried": []})

for r in range(1, ROUNDS + 1):
    with ThreadPoolExecutor(8) as pool:
        results = list(pool.map(lambda L: ask(prompt(L["arm"], L["history"][-1])), lineages))
    flat = [c for kids in results for c in kids]
    metrics, _ = score([c["rules"] for c in flat])
    it = iter(zip(flat, metrics))
    for L, kids in zip(lineages, results):
        scored = [{**c, **m, "round": r} for c, m in (next(it) for _ in kids)]
        L["tried"] += scored
        best = max(scored, key=lambda c: c["nn_dist"])
        cur = L["history"][-1]
        L["history"].append(best if best["nn_dist"] > cur["nn_dist"] else cur)
    for arm in ("map", "blind"):
        d = [L["history"][-1]["nn_dist"] for L in lineages if L["arm"] == arm]
        raw = [c["nn_dist"] for L in lineages if L["arm"] == arm for c in L["tried"] if c["round"] == r]
        print("round %d  %-5s  best-so-far median %.3f max %.3f | this round's children median %.3f" % (r, arm, np.median(d), max(d), np.median(raw)), flush=True)
    (here / "data/loop.json").write_text(json.dumps({"model": MODEL, "rounds": r, "lineages": lineages}, indent=1))

print()
for L in sorted(lineages, key=lambda L: -L["history"][-1]["nn_dist"]):
    h = L["history"]
    print("%-5s seed %d (%-8s) %s  -> %-16s p%2.0f  nearest %s" % (L["arm"], L["seed"], L["seed_arm"], " ".join("%.3f" % x["nn_dist"] for x in h), h[-1]["name"][:16], h[-1]["percentile"], h[-1]["nearest"][0][0]))
