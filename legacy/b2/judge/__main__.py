"""Offline B2 operator. Always isolate reviewed entrants. Return aggregates only."""

from pathlib import Path
from tempfile import TemporaryDirectory
import argparse, shutil, re, json, hashlib
from .schedule import load
from market82.arena import settings, contest
from market82.dataio import panel
from .client import Entrant


def main():
    p = argparse.ArgumentParser(description=__doc__)
    settings(p, private=True)
    p.add_argument("folders", nargs="+", type=Path)
    p.add_argument("--blocks", type=int)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    if a.schedule is not None:
        a.openings, a.schedule_sha256 = load(a.schedule, a.blocks, a.commitment)
        a.blocks = len(a.openings)
    elif a.commitment is not None:
        p.error("commitment requires a schedule")
    elif a.blocks is None:
        a.blocks = 1
    a.entrant_hashes = {}
    if a.blocks < 1 or a.output.exists():
        p.error("choose positive blocks and a new output folder")
    actors = {k: k for k in ("adaptive_one", "adaptive", "value_11")}
    with TemporaryDirectory() as tmp:
        for folder in a.folders:
            k = folder.name
            if not re.fullmatch("[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}", k) or k in actors:
                p.error("use unique, short ASCII names for submissions")
            dest = Path(tmp) / k
            dest.mkdir()
            for t in ("buyer.py", "model.json"):
                f = folder / t
                if f.is_symlink() or not f.is_file() or f.stat().st_size > 33554432:
                    p.error("an entry must contain ordinary buyer.py and model.json files <=32MiB")
                shutil.copyfile(f, dest / t)
            json.loads((dest / "model.json").read_text(encoding="utf-8"))
            a.entrant_hashes[k] = {
                t: hashlib.sha256((dest / t).read_bytes()).hexdigest() for t in ("buyer.py", "model.json")
            }
            actors[k] = dest
        # Only the numerical public development deck is bundled. There is no hidden-set CLI.
        rows, info = contest(panel(split="develop"), actors, a, secure=Entrant)
    print(
        "Isolated",
        info["external_actions"],
        "decisions;",
        rows[0]["wallets"],
        "paired wallets per method",
    )


if __name__ == "__main__":
    main()
