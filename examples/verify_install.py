"""Run the bundled development buyer and reconcile its receipts offline."""
import argparse
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys

def require(ok, reason):
    if not ok:
        raise SystemExit("FAIL: " + reason)

def verify(out):
    s = json.loads((out / "score.json").read_text(encoding="utf8"))
    require((s["panel"], s["track"], s["seed"], s["budget"]) == ("dev", "fixed", 12, 1000), "configuration")
    rows = [json.loads(line) for line in (out / "orders.jsonl").read_text(encoding="utf8").splitlines()]
    scale = 10**9
    for i, r in enumerate(rows, 1):
        bills = r["receipts"]
        require(r["panel"] == "dev" and len(bills) == r["calls"], f"panel or calls at row {i}")
        require(sum(Decimal(b["paid"]) * scale for b in bills) == r["paid"], f"receipts at row {i}")
        require(r["paid"] + r["remaining"] == 1000 * scale and r["remaining"] >= 0, f"balance at row {i}")
    correct, calls, paid = [sum(r[k] for r in rows) for k in ("correct","calls","paid")]
    require((len(rows), correct, calls, paid) == (1200, 661, 1994, 416624065742440), "reference totals; check the original package and dependencies")
    for a in (s["overall"], s["splits"]["dev"]):
        require((a["n"], a["calls"], a["complete"], a["rejected"]) == (1200, calls, 1200, 0), "score counts")
        require(abs(a["accuracy"] * len(rows) - correct) < 1e-8 and abs(a["mean_fee"] - paid / scale / len(rows)) < 1e-8, "score totals")
    print("PASS dev | 661/1200 | 1994 calls | mean fee 347.19 | 1200 balances reconciled")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    out = parser.parse_args().out.resolve()
    require(not out.exists(), "choose a new --out directory")
    root = Path(__file__).resolve().parents[1]
    subprocess.run([sys.executable, "-I", "-B", "tm.py", "real", "--panel", "dev",
                    "--buyer", "examples/real_buyer.py", "--out", str(out)], cwd=root, check=True)
    verify(out)
