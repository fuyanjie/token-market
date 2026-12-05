"""Build a disjoint, balanced short-task calibration set and score it before market replay."""
import argparse
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tokenmarket.backends import LocalHFRunner, MockLLM, parse_answer, render_task_prompt
from tokenmarket.config import load_config
from tokenmarket.tasks import GENERATORS, Task, build_synthetic_pool

HERE = Path(__file__).resolve().parent
MODELS = ["0.5", "1.5", "3", "7", "mock"]


def questions():
    cfg = load_config(str(ROOT / "configs/seller_contracts/market94.yaml"))
    reserved = {t.question for t in build_synthetic_pool(cfg)}
    rng = random.Random("market94-independent-history-20261205")
    items = []
    for kind, generate in GENERATORS.items():
        for difficulty in (1, 2, 3):
            for _ in range(4):
                question, gold = generate(rng, difficulty)
                while question in reserved:
                    question, gold = generate(rng, difficulty)
                reserved.add(question)
                items.append(Task(f"history-{len(items):03d}", kind, difficulty, question, gold))
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("model", choices=MODELS)
    ap.add_argument("--weights")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    items = questions()
    if args.model == "mock":
        cfg = load_config(str(ROOT / "configs/default.yaml"))
        prof = cfg["models"]["sim-fast-mock"]
        mock = MockLLM()
        outputs = []
        for t in items:
            answer = mock.solve(t, "sim-fast-mock", prof, 1., random.Random("history-mock-" + t.task_id))
            outputs.append((answer.answer, answer.raw, answer.reasoning_tokens))
    else:
        runner = LocalHFRunner(args.weights, args.threads, "float32")
        print("loading", args.model, flush=True)
        runner.load()
        print("generating", len(items), flush=True)
        result, _ = runner.generate([render_task_prompt(t) for t in items], 256)
        outputs = [(parse_answer(raw)[0], raw, n) for raw, n in result]
    with args.out.open("w") as f:
        for t, (answer, raw, n) in zip(items, outputs, strict=True):
            f.write(json.dumps(dict(model=args.model, id=t.task_id, kind=t.task_type, difficulty=t.difficulty,
                                    question=t.question, gold=t.gold, answer=answer, correct=int(answer==t.gold),
                                    tokens=n, text=raw),ensure_ascii=False)+"\n")


if __name__ == "__main__":
    main()
