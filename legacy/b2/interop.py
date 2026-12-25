"""Test exported buyers one public view at a time on the development deck only."""

import argparse, json, hashlib
from pathlib import Path
from collections import Counter
from tempfile import TemporaryDirectory
from market82.arena import settings, rules
from market82.buyers import buyer
from market82.client import External
from market82.episode import Episode
from market82.evaluate import deployment
from market82.dataio import panel
from market82.standalone import build, POLICIES


def canonical(v):
    return json.dumps(v, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf8")


class Divergence(Exception):
    """First public action difference. Never print hidden fields or task text."""


def external_copy(src, dest):
    if src.is_symlink() or not src.is_dir():
        raise ValueError("Use an ordinary entrant folder.")
    dest.mkdir()
    h = {}
    for name in ("buyer.py", "model.json"):
        path = src / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 32 * 1024**2:
            raise ValueError("Two ordinary files up to 32 MiB each required.")
        data = path.read_bytes()
        if name == "model.json":
            json.loads(data.decode("utf8"))
        (dest / name).write_bytes(data)
        h[name] = hashlib.sha256(data).hexdigest()
    return h


def plans(deck, mode, method):
    parser = argparse.ArgumentParser()
    settings(parser)
    basic = parser.parse_args([])
    pilot = rules(deck, basic).pilot
    if mode == "smoke":
        yield "smoke", basic.market, 0, rules(deck, basic)
        return
    for seat, k in enumerate("ABCDEH"):
        a = parser.parse_args([])
        a.market = k
        a.pricing = "P0" if k in "BH" else "P1"
        a.limits = "equal" if k in "CD" else "open"
        a.feedback = "sample" if k in "ACD" else "none"
        a.budget = [200, 350, 650, 1000, 650, 650][seat]
        yield "sweep", k, seat, rules(deck, a, 13 + seat, 0 if pilot else 2 * seat + 1)
    if mode == "full" and method in ("adaptive", "invoice", "recourse", "value_11"):
        for rotation in range(1 if pilot else 12):
            for seat in range(6):
                yield "balanced", basic.market, seat, rules(deck, basic, 38, rotation)


def equality(launch, method, deck, folder, stage, market_name, seat, cfg, signature):
    focal = buyer(method)
    session = Episode(deck, cfg, seat)
    z = Counter()
    times = set()
    transcript = hashlib.sha256()
    with launch(folder) as external:
        obs = session.reset()
        while obs is not None:
            times.add(obs["time"])
            x = canonical(obs)
            received = external.select(obs)
            internal = focal.select(obs)
            if canonical(internal) != canonical(received):
                raise Divergence(
                    f"action mismatch baseline={method} stage={stage} market={market_name} "
                    f"seat={seat} cycle={cfg.cycle} time={obs['time']} "
                    f"wave={len(obs['history'])} decision={external.calls}"
                )
            assert canonical(obs) == x
            payload = x + b"\n" + canonical(received) + b"\n"
            signature.update(payload)
            transcript.update(payload)
            z["decisions"] += 1
            if obs["history"]:
                z["continuations"] += 1
            if obs.get("feedback"):
                z["feedback_steps"] += 1
            if "buy" in received:
                z["buy_calls"] += 1
            if obs["history"] and "buy" in received:
                z["additions"] += 1
            obs = session.step(received)
        assert len(times) == 40 and z["decisions"] == external.calls

    class CheckReplay:
        def __init__(self):
            self.actor = buyer(method)
            self.transcript = hashlib.sha256()
            self.steps = 0

        def select(self, observation):
            x = canonical(observation)
            action = self.actor.select(observation)
            self.transcript.update(x + b"\n" + canonical(action) + b"\n")
            self.steps += 1
            return action

    replay = CheckReplay()
    again, market = deployment(deck, cfg, seat, replay)
    assert replay.transcript.digest() == transcript.digest(), (method, stage, seat, "observations differ")
    assert replay.steps == z["decisions"]
    z["replayed_views"] = replay.steps
    assert again == session.score and session.statements == market.statements[seat]
    assert session._market.ledger == market.ledger
    assert abs(again["paid"] + again["left"] - 40 * cfg.budget) < 1.0e-5
    z.update(wallets=1, commissions=40, market_orders=len(market.ledger), focal_orders=again["orders"])
    return z


def check(a):
    if a.output and a.output.exists():
        raise ValueError("Choose a new file")
    if a.isolate:
        from judge.client import Entrant

        launch = Entrant
    else:
        launch = External
    base = Path(__file__).resolve().parent
    info = (base / "SHA256SUMS").read_bytes()
    for line in info.decode().splitlines():
        h, f = line.split("  ", 1)
        path = (base / f).resolve()
        assert path.is_relative_to(base) and not (base / f).is_symlink()
        assert h == hashlib.sha256(path.read_bytes()).hexdigest(), f
    deck = panel(split="develop")
    amounts = Counter()
    stats = {}
    stages = Counter()
    ids = list(dict.fromkeys(a.names or sorted(POLICIES)))
    assert set(ids) <= set(POLICIES)
    with TemporaryDirectory() as scratch:
        for name in ids:
            folder = Path(scratch) / name
            h = external_copy(a.entrant, folder) if a.entrant else build(name, folder)
            assert set(p.name for p in folder.iterdir()) == set(h) == {"buyer.py", "model.json"}
            signature = hashlib.sha256()
            n = Counter()
            for stage, market_name, seat, cfg in plans(deck, a.mode, name):
                n.update(equality(launch, name, deck, folder, stage, market_name, seat, cfg, signature))
                stages[stage] += 1
            stats[name] = dict(files=h, action_digest=signature.hexdigest(), matched=dict(n))
            print("matched", name, n["wallets"], n["decisions"], n["additions"], flush=True)
            amounts.update(n)
    done = dict(
        protocol=json.loads((base/"market82/data/run.json").read_text()),
        scope="b2" if "ll" in deck[0]["nodes"][0]["shown"] else "pilot",
        split="develop",
        training_manifest=hashlib.sha256(info).hexdigest(),
        mode=a.mode,
        isolated=a.isolate,
        methods=len(stats),
        regimes=dict(stages),
        counts=dict(amounts),
    )
    if not a.names and a.mode == "full":
        assert set(stats) == set(POLICIES) and done["methods"] == 60
        assert amounts["wallets"] == 360 + 4 * (72 if done["scope"] == "b2" else 6)
        assert all(
            amounts[k] > 0 for k in ("market_orders", "feedback_steps", "additions", "continuations")
        )
    if a.output:
        with a.output.open("x", encoding="utf8") as f:
            json.dump(dict(checked=stats, summary=done), f, ensure_ascii=False, sort_keys=True, indent=2)
            f.write("\n")
    print(
        "submitted policy matched" if a.entrant else "baseline equivalence",
        json.dumps(done, sort_keys=True),
        flush=True,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Assertions required.")
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--isolate", action="store_true")
    p.add_argument("--mode", choices=("smoke", "sweep", "full"), default="smoke")
    p.add_argument("--output", type=Path)
    p.add_argument("names", nargs="*")
    p.add_argument(
        "--entrant",
        type=Path,
        help="Check your own reviewed two-file buyer against one named baseline on development inputs.",
    )
    a = p.parse_args()
    if a.entrant and (len(a.names) != 1 or a.output):
        p.error("--entrant requires a single named baseline and cannot issue a parity certificate")
    try:
        check(a)
    except Divergence as e:
        p.exit(3, str(e) + "\n")
