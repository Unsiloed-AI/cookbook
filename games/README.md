# Board game gaps

Can an LLM invent a board game that isn't a remix of ones it has seen? This repo maps 887 two-player games by their rules, asks Claude to invent games for the empty spots, and makes the one that landed furthest from everything else playable.

## The map

[`map.html`](map.html) is a 3D map of the games, placed by an embedding of each game's rules, so games that play alike sit close together. The invented games are marked on it with their distance to the nearest known game.

![The map](media/map.gif)

## The game

[`lever.html`](lever.html) is Lever, the invented game furthest from every known one. Each player has three dominoes on a 6x6 board. You pin one end and swing the other, and swinging into an enemy domino shoves it off. Two players, one screen.

![Lever](media/lever.gif)

## Open them

Both are hosted at [unsiloed.ai/fun-projects/board-game-map.html](https://www.unsiloed.ai/fun-projects/board-game-map.html).

Each is also a single self-contained HTML file, so you can run them locally:

```bash
git clone https://github.com/Unsiloed-AI/cookbook && cd cookbook/games
open map.html     # needs internet for Plotly
open lever.html   # works offline
```

## How they were made

| Folder | What's in it |
| --- | --- |
| [`map-src/`](map-src) | Python pipeline, numbered in run order: parse the games, embed the rules, find gaps, ask Claude for games in the gaps, hill-climb them further out, build `map.html`. Outputs of each step are in `map-src/data/`. |
| [`game-src/`](game-src) | Lever's rules engine, page template, and the self-play scripts used to tune the rules. `node game-src/build.js` rebuilds `lever.html`. |

To rerun the map pipeline from this folder:

```bash
pip install -r map-src/requirements.txt
git clone --depth 1 https://github.com/Ludeme/Ludii map-src/data/ludii
echo "ANTHROPIC_API_KEY=..." > .env   # steps 04 and 05 only

python map-src/01_parse.py map-src/data/ludii/Common/res/lud map-src/data/games.json
python map-src/02_embed.py
python map-src/03_gaps.py
python map-src/04_generate.py
python map-src/05_loop.py
python map-src/06_map.py
```

## Credits and licence

Game rules come from the [Ludii](https://github.com/Ludeme/Ludii) game library (Digital Ludeme Project), licensed [CC BY-NC-ND 4.0](https://creativecommons.org/licenses/by-nc-nd/4.0/). The rules text in `map.html` and `map-src/data/` stays under that licence, not this repository's. Embeddings use [BAAI/bge-large-en-v1.5](https://huggingface.co/BAAI/bge-large-en-v1.5).
