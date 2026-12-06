"""Parse Ludii .lud files into games.json (two-player games with a rules text)."""
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
out = Path(sys.argv[2])


def field(text, name):
    m = re.search(r'\(%s\s+"((?:[^"\\]|\\.)*)"\)' % name, text, re.S)
    return re.sub(r"\s+", " ", m.group(1).replace('\\"', '"')).strip() if m else None


def n_players(text):
    m = re.search(r"\(players\s+(\d+)\)", text)
    if m:
        return int(m.group(1))
    m = re.search(r"\(players\s+\{(.*?)\}\s*\)", text, re.S)
    if m:
        return len(re.findall(r"\(player\s", m.group(1)))
    return None


games = []
skipped = {"players": 0, "rules": 0}
for f in sorted(root.rglob("*.lud")):
    text = f.read_text(errors="replace")
    rules = field(text, "rules")
    if n_players(text) != 2:
        skipped["players"] += 1
        continue
    if not rules or len(rules) < 40:
        skipped["rules"] += 1
        continue
    games.append(
        {
            "name": f.stem,
            "category": "/".join(f.relative_to(root).parts[:-1]),
            "rules": rules,
            "description": field(text, "description"),
            "date": field(text, "date"),
        }
    )

out.write_text(json.dumps(games, indent=1, ensure_ascii=False))
print(len(games), "games kept; skipped", skipped)
