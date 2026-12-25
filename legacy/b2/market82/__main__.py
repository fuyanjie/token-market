"""Build, fit and replay a Token Market B2 buyer offline."""

import argparse, json, shutil
from contextlib import ExitStack
from pathlib import Path
from .arena import rules, settings
from .client import Trace, External
from .buyers import buyer
from .episode import Episode
from .planning import WEIGHTS
from .dataio import panel
from .fit import train
from .invoice import fit

ROOT = Path(__file__).parent


def main():
    main = argparse.ArgumentParser(description=__doc__)
    sub = main.add_subparsers(dest="command", required=True)
    play = sub.add_parser("play")
    settings(play)
    play.add_argument("--policy", default="adaptive")
    play.add_argument("--buyer", type=Path)
    play.add_argument("--split", choices=["train", "develop"], default="develop")
    play.add_argument("--seat", type=int, choices=range(6), default=0)
    play.add_argument("--cycle", type=int, choices=range(12), default=0)
    play.add_argument("--trace", type=Path)
    play.add_argument("--statement", type=Path)
    demo = sub.add_parser("init")
    demo.add_argument("dest", type=Path)
    demo.add_argument(
        "--example", choices=("lowest", "relay", "repair", "wallet", "entrant"), default="entrant"
    )
    demo.add_argument("--weights", type=Path, default=WEIGHTS)
    fitcmd = sub.add_parser("train")
    fitcmd.add_argument("dest", type=Path)
    a = main.parse_args()
    if a.command in ("train", "init"):
        if a.dest.exists():
            main.error("choose an unused destination")
        if a.command == "train":
            cards = panel()
            a.dest.mkdir(parents=True)
            train(cards, a.dest / "policy.json")
            (a.dest / "invoice.json").write_text(json.dumps(fit(cards), separators=(",", ":")))
        else:
            src = ROOT / "examples" / (a.example + ".py")
            if a.example == "entrant":
                a.dest.mkdir(parents=True)
                shutil.copyfile(src, a.dest / "buyer.py")
                # The example only needs arm summaries, not individual training outcomes.
                data = json.loads(a.weights.read_text())
                info = {
                    k: {
                        "arms": {
                            kind: [
                                {
                                    field: z
                                    for field, z in row.items()
                                    if field
                                    in ("op", "models", "last", "tail", "mean", "future", "nlegs")
                                }
                                for row in arms
                            ]
                            for kind, arms in h["arms"].items()
                        }
                    }
                    for k, h in data.items()
                }
                (a.dest / "model.json").write_text(json.dumps(info, separators=(",", ":")))
            else:
                shutil.copyfile(src, a.dest)
        return
    deck = panel(split=a.split)
    cfg = rules(deck, a, cycle=a.cycle)
    env = Episode(deck, cfg, seat=a.seat)
    if a.statement and a.statement.exists():
        main.error("statement file exists")
    with ExitStack() as stack:
        bot = stack.enter_context(External(a.buyer)) if a.buyer else buyer(a.policy)
        if a.trace:
            bot = Trace(bot, stack.enter_context(a.trace.open("x", encoding="utf-8")))
        v = env.reset()
        while v is not None:
            v = env.step(bot.select(v))
    if a.statement:
        with a.statement.open("x", encoding="utf-8") as f:
            for r in env.statements:
                print(json.dumps(r, ensure_ascii=False), file=f)
    print(json.dumps(env.score, ensure_ascii=False))


if __name__ == "__main__":
    main()
