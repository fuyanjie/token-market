"""Paired developer arena and the public parts of the operator runner (standard library)."""

import argparse, json
from collections import Counter
from pathlib import Path
from contextlib import nullcontext
from .dataio import panel
from .terms import regime
from .catalog import ALL
from .buyers import PEERS
from .evaluate import deployment, results, write


def settings(parser, *, private=False):
    parser.add_argument("--budget", type=int, default=650)
    parser.add_argument("--pricing", choices=["P0", "P1", "P1_ds2", "R1", "R2", "R4", "R8"], default="P1")
    parser.add_argument("--market", choices=tuple("ABCDEH"), default="E")
    parser.add_argument("--limits", choices=["open", "equal"], default="open")
    parser.add_argument("--feedback", choices=["none", "sample"], default="none")
    parser.add_argument(
        "--seller",
        choices=["context", "myopic", "history", "lookahead", "decay", "always"],
        default="context",
    )
    parser.add_argument("--seconds", type=float, default=6.4)
    parser.add_argument("--cost", type=float, default=60)
    parser.add_argument("--geography", choices=["original", "local", "open", "wide"], default="original")
    choice = parser.add_mutually_exclusive_group() if private else parser
    if private:
        choice.add_argument("--schedule", type=Path)
        parser.add_argument("--commitment", help="Require the announced SHA-256 of the opening schedule")
    choice.add_argument(
        "--seed", type=int, default=51, help="First integer opening; the next one increments by 1."
    )


def rules(deck, a, block=0, cycle=0):
    mixed = "ll" in deck[0]["nodes"][0]["shown"]
    assert Counter(z["task"]["kind"] for z in deck).most_common()[0][1] == 24 and len(deck) == 240
    assert all(
        set(c["nodes"][c["first"]["direct"]]["shown"]) == set(ALL if mixed else ["q0", "q2", "q4", "q9"])
        for c in deck
    )
    n = a.openings[block] if hasattr(a, "openings") else a.seed + block
    return regime(
        a.market,
        budget=a.budget,
        pricing=a.pricing,
        limits=a.limits,
        feedback=a.feedback,
        layout=525013 + n * 293,
        order=103110 + n * 773,
        cycle=cycle,
        supply="mixed" if mixed else "qwen",
        pilot=not mixed,
        seconds=a.seconds,
        queue=0.5,
        quantum=0.75,
        cost=a.cost,
        geography=a.geography,
        seller=a.seller,
    )


def contest(deck, actors, a, *, secure=None, reference=(), text=False):
    assert a.blocks > 0 and len(actors) > 0
    scores = []
    calls = 0
    base = rules(deck, a)
    rotations = 1 if base.pilot else 12
    for b in range(a.blocks):
        for cycle in range(rotations):
            cfg = rules(deck, a, b, cycle)
            for seat in range(6):
                for label, actor in actors.items():
                    with (
                        secure(actor) if secure and isinstance(actor, Path) else nullcontext(actor) as bot
                    ):
                        row, env = deployment(deck, cfg, seat, bot, text=text)
                        if secure and isinstance(actor, Path):
                            calls += bot.calls
                        if abs(env.opening[seat] - row["left"] - row["paid"]) > 2e-6:
                            raise ArithmeticError("balance mismatch")
                        scores.append(
                            dict(block=b, supply=cfg.supply, cycle=cycle, seat=seat, policy=label, **row)
                        )
    board = results(scores)
    assert all(z["wallets"] == a.blocks * 6 * rotations for z in board)
    board.sort(key=lambda x: (-x["UG"], -x["G"], x["paid"], x["policy"]))
    scope = dict(
        panel="local ten-service" if not base.pilot else "local four-service",
        protocol=json.loads((Path(__file__).parent/'data/run.json').read_text()),
        isolation=('trusted-process' if getattr(a,'trusted_local',False) else 'linux-bwrap') if secure else 'none',
        seats=6,
        peers=PEERS,
        blocks=a.blocks,
        cycles=rotations,
        mode="signals" if not text else "text",
        tasks=len(deck),
        reference=next(iter(actors)),
        market=a.market,
        external_actions=calls,
        version="0.4.0",
        settings={k: v for k, v in vars(base).items() if k not in ("layout", "order")},
    )
    if secure:
        scope["schedule_sha256"] = getattr(a, "schedule_sha256", None)
        scope["selection"] = "private" if scope["schedule_sha256"] else "replay"
        scope["entries"] = getattr(a, "entrant_hashes", {})
    if a.output:
        a.output.mkdir(parents=True, exist_ok=False)
        write(a.output / "board.csv", board)
        if not secure:
            write(a.output / "wallets.csv", scores)
            scope["seed"] = a.seed
        (a.output / "scope.json").write_text(json.dumps(scope, ensure_ascii=False, indent=2) + "\n")
    return board, scope


def comparative():
    p = argparse.ArgumentParser(description=__doc__)
    settings(p)
    p.add_argument("--split", choices=["develop", "train"], default="develop")
    p.add_argument("--blocks", "--layouts", type=int, default=1)
    p.add_argument("--output", type=Path)
    p.add_argument("actors", nargs="+")
    a = p.parse_args()
    if a.blocks < 1 or (a.output and a.output.exists()):
        p.error("choose a positive opening count and unused output folder")
    actors = {}
    for name in a.actors:
        actor = Path(name)
        if not actor.is_file() and not (actor / "buyer.py").is_file():
            actor = name
        k = actor.name if isinstance(actor, Path) else name
        if k in actors:
            p.error("duplicate policy name")
        actors[k] = actor
    rows, _ = contest(panel(split=a.split), actors, a)
    for r in rows:
        print(
            json.dumps(
                {
                    k: r[k]
                    for k in (
                        "policy",
                        "blocks",
                        "wallets",
                        "UG",
                        "delta_UG",
                        "U",
                        "UD",
                        "paid",
                        "orders",
                    )
                }
            )
        )
