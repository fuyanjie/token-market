"""Host paths for constructing the evaluator's transaction bank."""

import csv
import json
import os
from pathlib import Path

BASE = Path(os.environ.get("BASE", Path.cwd().parent))
HOME = Path(os.environ.get("TOKEN_MARKET_DATA", BASE.parent))
SOURCES = Path("sources")
PRIVATE = Path("private")
WORK = Path("work")
TABLES = Path("tables")
FAN = HOME / "fanout-dev"
FRAMES = BASE / "frames"
TRACKS = ("wiki", "tat", "bundle", "fin", "mu", "fan")
OPEN = ("train", "develop", "confirm")
SPLITS = OPEN
HISTORY = BASE / "market-unified"


def load(p):
    return json.loads(Path(p).read_text())


def save(p, x):
    p = Path(p)
    p.parent.mkdir(exist_ok=True, parents=True)
    p.write_text(json.dumps(x, ensure_ascii=False, separators=(",", ":")))


def records(p):
    with Path(p).open() as f:
        for row in f:
            yield json.loads(row)


def table(name, rows):
    rows = list(rows)
    if not rows:
        return
    path = TABLES / (name + ".csv")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
