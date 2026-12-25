"""Export an editable two-file entrant from one of the 60 primary baselines.

The exporter runs in the training installation. The generated buyer has no
dependencies outside its model.json, stdin and the Python standard library.
Only reviewed, explicitly named decision definitions are copied.
"""

import argparse, ast, hashlib, json
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
FAMILIES = {
    "Planner": "adaptive adaptive_decompose adaptive_one adaptive_retry adaptive_myopic dp linucb one patch_only retry_conditional retry_syntax retry_unconditional",
    "Integrated": "integrated with_checks with_rows",
    "Fixed": "cascade execute plan_local table_direct table_fields table_pair table_plan",
    "TierBuyer": "chain",
    "Simple": "affordable avoid champion trainbest",
    "ValueBuyer": "value_00 value_10 value_01 value_11",
    "Recourse": "recourse recourse_one recourse_split recourse_retry recourse_static",
    "InvoiceBuyer": "invoice invoice_private invoice_public invoice_prior invoice_later invoice_one invoice_split invoice_retry invoice_flag",
    "Verify": "verify9_value",
    "RowBuyer": "row_review",
    "Router": "pair_sw pair_sw_value rescue_net",
    "Workload": "remaining remaining_one pooled pooled_one",
    "Rollout": "rollout rollout_all rollout_type rollout_current",
    "Jackknife": "jackknife_split jackknife_family",
}
POLICIES = {k: family for family, methods in FAMILIES.items() for k in methods.split()}

BASE = {
    "catalog": "TIERS LEVEL",
    "buyers": "STOP quote reliability shop_index allocate buy first close needs_check",
    "fit": "condition",
    "context": "features from_view scale status",
    "online": "segments price dot Linear",
    "planning": "GRID PRIOR REPLACEMENTS REMEDIES CONTEXT STRATEGIES TRANSFER single frontier reserve value_at Planner",
}
EXTRA = {
    "Integrated": {"planning": "Integrated"},
    "Fixed": {"buyers": "Fixed"},
    "TierBuyer": {"buyers": "TierBuyer"},
    "Simple": {"value": "Simple"},
    "ValueBuyer": {
        "recourse": "STRUCTURAL RECOVERY KEEP observed",
        "value": "VARIANTS se dispersion clamp ValueBuyer",
    },
    "InvoiceBuyer": {"invoice": "BUYERS InvoiceBuyer"},
    "Recourse": {"recourse": "STRUCTURAL RECOVERY KEEP observed Recourse"},
    "Verify": {"checks": "CHECKS Verify"},
    "RowBuyer": {"rows": "RowBuyer"},
    "Router": {"routers": "STRUCTURE receipt sigmoid forecast local_preference Router"},
    "Workload": {"planning": "Integrated", "remaining": "Value Workload"},
    "Rollout": {"rollout": "NAMES observe forecast Rollout"},
    "Jackknife": {
        "context": "ridge",
        "paired": "NAMES leave_out description fitted_values dispersion Jackknife",
    },
}

HEADER = '''"""Editable Token Market B2 entrant. One instance for one wallet."""
import json,sys
from math import sqrt,ceil,prod,exp,log,log1p
from functools import lru_cache
from bisect import bisect_right
from statistics import mean
from collections import Counter,defaultdict

WEIGHTS="policy"
FILE="invoice"
GATE="rollout"

def load_weights(name):
    return model[name]
'''

BELIEFS = """
def read(name):
    return model[name]

def book():
    return {"floor": model["floor"]}

def prior(zone,level):
    return tuple(model["public_prior"][zone + str(level)])
"""
HISTORY = """
@lru_cache(maxsize=32)
def history(path,kind,limits):
    g=model["folds"][limits][kind]
    def key(k):
        if isinstance(k,str):
            return k
        op,models,tail,last=k
        return op,tuple(models),tail,last
    return {key(k):score for k,score in g["returns"]},g["features"]
"""


@lru_cache(maxsize=80)
def extract(module, fields):
    source = (ROOT / (module + ".py")).read_text("utf8")
    lines = source.splitlines()
    chosen = {}
    for obj in ast.parse(source).body:
        key = getattr(obj, "name", None)
        if isinstance(obj, ast.Assign) and len(obj.targets) == 1:
            key = getattr(obj.targets[0], "id", None)
        if key not in fields.split():
            continue
        first = min([obj.lineno] + [e.lineno for e in getattr(obj, "decorator_list", [])])
        x = lines[first - 1 : obj.end_lineno]
        # Dependencies of integrated buyers are provided by the definitions above.
        x = [
            t
            for t in x
            if t.strip()
            not in {
                "from .rows import full_order",
                "from .rows import changes",
                "from .context import status",
                "from .checks import revisions",
            }
        ]
        if key == "Jackknife":
            (i,) = [
                j
                for j, t in enumerate(x)
                if t.strip().startswith("path = self.training or DEFAULT.parent ")
            ]
            x[i] = '            path = "training"'
        chosen[key] = "\n".join(x)
    if set(chosen) != set(fields.split()):
        raise ValueError((module, set(fields.split()) - set(chosen)))
    return "# " + module + "\n" + "\n\n".join(chosen[k] for k in fields.split())


def program(name):
    family = POLICIES[name]
    parts = [HEADER]
    if family not in ("Fixed", "TierBuyer"):
        parts.extend(extract(m, s) for m, s in BASE.items())
    else:
        parts.extend(extract(m, BASE[m]) for m in ("catalog", "buyers"))
    if family in ("ValueBuyer", "InvoiceBuyer"):
        parts.extend(
            (BELIEFS, extract("terms", "MODES"), extract("invoice", "RATES TYPES feature cell Beliefs"))
        )
    if family in ("Integrated", "ValueBuyer", "Workload", "Verify", "RowBuyer"):
        parts.extend(
            (
                extract("review", "basket"),
                extract("rows", "full_order changes"),
                extract("checks", "revisions"),
            )
        )
    if family == "Jackknife":
        parts.append(HISTORY)
    if family == "Rollout":
        parts.append("load_gate=load_weights")
    parts.extend(extract(k, v) for k, v in EXTRA.get(family, {}).items())
    parts.append(
        """if __name__ == "__main__":
    with open(sys.argv[1],encoding="utf8") as source:
        model=json.load(source)
    if model["name"] != %r:
        raise ValueError("Mismatched parameters")
    agent=%s(model["name"])
    for message in sys.stdin:
        command=agent.select(json.loads(message))
        print(json.dumps(command,allow_nan=False,separators=(",",":")),flush=True)
"""
        % (name, family)
    )
    src = "\n\n".join(parts)
    parse = ast.parse(src)
    if any(
        (isinstance(t, ast.ImportFrom) and t.level)
        or (
            isinstance(t, ast.Name)
            and t.id in ("DEFAULT", "read_deck", "eval", "exec", "__import__", "compile", "Path")
        )
        for t in ast.walk(parse)
    ):
        raise ValueError("Unexpected runtime dependency")
    return src.encode("utf8")


@lru_cache(maxsize=1)
def folds():
    from .paired import history
    from .dataio import DEFAULT
    from .planning import WEIGHTS

    arms = next(iter(json.loads(WEIGHTS.read_text()).values()))["arms"]
    out = {}
    for limit in ("open", "equal"):
        out[limit] = {}
        for kind in arms:
            y, features = history(DEFAULT, kind, limit)
            assert len(features) == 24 and all(0 <= s <= 1 for r in y.values() for s in r)
            out[limit][kind] = dict(returns=list(y.items()), features=features)
    return out


def payload(name):
    family = POLICIES[name]
    data = ROOT / "data"
    params = dict(name=name)
    if family not in ("Fixed", "TierBuyer"):
        params["policy"] = json.loads((data / "policy.json").read_text())
    if family in ("InvoiceBuyer", "ValueBuyer"):
        from .invoice import prior

        counts = json.loads((data / "market.json").read_text())["counts"]
        params.update(
            public_prior={k: prior(k[:-1], int(k[-1])) for k in counts},
            invoice=json.loads((data / "invoice.json").read_text()),
            floor=json.loads((data / "meter.json").read_text()),
        )
    if family == "Rollout":
        params["rollout"] = json.loads((data / "rollout.json").read_text())
    if family == "Jackknife":
        params["folds"] = folds()
    # Preserve insertion order. Tie-breaking in the reference depends on the order of arms.
    return json.dumps(params, separators=(",", ":"), allow_nan=False).encode("utf8")


def build(name, path):
    files = {"buyer.py": program(name), "model.json": payload(name)}
    if max(map(len, files.values())) > 32 * 1024**2:
        raise ValueError("Entry exceeds the operator per-file limit")
    path.mkdir(parents=True, exist_ok=False)
    result = {}
    for k, data in files.items():
        (path / k).write_bytes(data)
        result[k] = hashlib.sha256(data).hexdigest()
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=sorted(POLICIES))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.name, args.folder), sort_keys=True))
