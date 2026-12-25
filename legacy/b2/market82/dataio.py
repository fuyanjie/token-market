"""Offline numerical task decks. Only the evaluator opens a deck."""

import gzip
import json
from pathlib import Path

DEFAULT = Path(__file__).parent / "data" / "train.jsonl.gz"


def read_deck(path=DEFAULT):
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return [json.loads(line) for line in f]


EXTENSIONS = (
    "tools",
    "evidence",
    "itemized",
    "archived",
    "question",
    "unified",
    "tables",
)


def installed(folder):
    return tuple(k for k in EXTENSIONS if (Path(folder) / f"{k}.jsonl.gz").is_file())


PANELS = ("main", "tables", "b2")


def panel(name="main", fold=0, path=None, *, split="train"):
    if name not in PANELS or fold != 0 or split not in ("train", "develop"):
        raise ValueError("B2 offers only the ten-task train and develop panels")
    if path and split != "train":
        raise ValueError("Load a custom assessor deck explicitly with read_deck")
    src = path or DEFAULT.parent / ("dev-main.jsonl.gz" if split == "develop" else "train.jsonl.gz")
    cards = read_deck(src)
    if len(cards) != 240:
        raise ValueError("The ten-task panel must have 240 parents")
    return cards


def historical_training(root=DEFAULT.parent):
    return {
        kind: [c for i in range(3) for c in read_deck(Path(root) / f"{kind}-fold{i}.jsonl.gz")]
        for kind in ("raw", "given")
    }


def save_deck(cards, path):
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("wb") as dst, gzip.GzipFile(filename="", fileobj=dst, mode="wb", mtime=0) as f:
        for card in cards:
            f.write((json.dumps(card, ensure_ascii=False, separators=(",", ":")) + "\n").encode())
