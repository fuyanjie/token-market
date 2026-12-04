"""Rebuild the frozen two-service panel from the two public test splits."""
import argparse
import json
import random
import re
from pathlib import Path


def build(data):
    seen = {json.loads(line)["question"] for line in (data/"long_tasks.jsonl").read_text().splitlines()}
    rng = random.Random(1202)
    rows = []
    for source in ("gsm8k","math500"):
        eligible = []
        for i, line in enumerate((data/"raw"/f"{source}_test.jsonl").read_text().splitlines()):
            raw = json.loads(line)
            question = raw.get("question",raw.get("problem"))
            answer = raw["answer"].split("####")[-1].strip().replace(",","")
            if question in seen or not re.fullmatch(r"-?[0-9]+",answer) or raw.get("level",3) < 3:
                continue
            seen.add(question)
            eligible.append(dict(id=f"{source}_{i:04}",question=question,source=source,gold=int(answer)))
        for j, task in enumerate(rng.sample(eligible,96)):
            task["split"] = "calibration" if j<24 else "history" if j<48 else "test"
            rows.append(task)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=Path(__file__).resolve().parents[2]/"data")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.write_text("".join(json.dumps(r)+"\n" for r in build(args.data)))
