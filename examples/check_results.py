"""Check the published aggregates and the figures. CPU only, standard library only.
This never loads a checkpoint, an order log or a question-level array.
"""
import json
import math
import sys
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import evidence


def near(a, b, label):
    if not math.isclose(float(a), float(b), abs_tol=1e-9, rel_tol=1e-10):
        raise ValueError(f"{label} differs ({a}, {b})")


def require(condition, label):
    if not condition:
        raise ValueError(label)


def pareto(board):
    """The fifteen displayed points, with no interpolation or holdout tuning."""
    def dominated(u):
        return any(v["fee"] <= u["fee"] and v["score"] >= u["score"]
                   and (v["fee"] < u["fee"] or v["score"] > u["score"]) for v in board)
    return sorted((r for r in board if not dominated(r)), key=lambda r: r["fee"])


def check():
    board, tests = evidence.reproduce()
    by = {r["method"]: r for r in board}
    require(len(tests) == 11 and len(by) == 15, "test families / settings")
    sources = evidence.read("sources")
    require(len({r["来源"] for r in sources}) == len(sources) == 15, "source inventory")
    require(sum(int(r["题数"]) for r in sources) == 14400, "task count")
    require(sum(int(r["材料簇"]) for r in sources) == 3600, "material count")
    menu = json.loads((ROOT / "open/spec.json").read_text(encoding="utf-8"))["menu"]
    require(len(menu) == 30 and Counter(k[0] for k in menu) ==
            dict(D=9, P=2, H=2, Y=3, G=3, J=3, F=3, K=1, V=4), "workflow inventory")
    config = json.loads((ROOT / "market.json").read_text(encoding="utf-8"))
    require((config["slots"], config["rounds"], config["rotations"]) == (2, 40, 24), "wallet settings")
    market = config["rows"]
    require(len({(r[0], r[2]) for r in market}) == 108, "duplicate listing")
    require(set(Counter(r[0] for r in market).values()) == {3}, "listings per shop")
    require(Counter(a for s, a in {(r[0], r[1]) for r in market}) ==
            {"只诚实": 22, "私自换模": 5, "降低上限": 5, "降限兼保底计费": 4}, "eligibility mix")
    require((len(market), len({t[0] for t in market}), len({t[2] for t in market})) == (108, 36, 9), "listings")
    front = pareto(board)
    require([r["method"] for r in front] == ["CAP", "BEST-Route", "Direct", "PILOT", "Dynamic", "MasRouter"], "observed frontier")
    full=pareto([r for r in board if r["done"]==1])
    require([r["method"]for r in full]==["BEST-Route","Direct","PILOT","Dynamic"],"full submission frontier")
    require(set(by)==set(evidence.METHODS) and len(evidence.read("fixed_seeds"))==75,"one setting per method")
    require(len(evidence.read("fixed_panels"))==375,"all panels")
    require(sum(int(r["stop"])for r in evidence.read("extra_decisions") if r["method"]=="CAP")==9475,"CAP abstentions")
    require(all(r["initial"]!="K88" for r in evidence.read("extra_routes") if r["method"]=="BEST-Route"),"K88 usage")
    require(sum(int(r["n"])for r in evidence.read("extra_routes") if r["method"]=="UniScale" and r["initial"]=="G88")==21926,"G88 usage")
    for key,count in [("extra_paid",1109),("adopt",347),("keep",762),("corrected",24),("spoiled",11)]:
        require(sum(int(r[key])for r in evidence.read("extra_decisions") if r["method"]=="Select-Then-Decompose")==count,key)
    require(len(evidence.read("wallet"))==6 and {r["strategy"] for r in evidence.read("wallet")}=={"Dynamic"},"wallet")
    economy = {r["method"]: r for r in evidence.read("economy")}
    require(len(evidence.read("economy")) == 3, "economy rows")
    require(set(economy) == {"Solo", "Econ90", "Core.Econ90"}, "economy controls")
    for k, v in economy.items():
        require(v["panel"] == "all" and float(v["n"]) == 4400, "economy denominator")
        k="Dynamic" if k=="Econ90" else k
        if k in by:
            for measure in ("score", "fee", "calls"):
                near(v[measure], by[k][measure], k + "." + measure)
    for k, q, fee in [("Solo", 1.95, -30.18), ("Core.Econ90", 3.67, 49.85)]:
        near(round(100*(by["Dynamic"]["score"] - float(economy[k]["score"])), 2), q, "score change")
        near(round(by["Dynamic"]["fee"] - float(economy[k]["fee"]), 2), fee, "fee change")
    near(round(by["Dynamic"]["cost_change_pct"], 2), -11.78, "relative cost")
    schedules = evidence.read("learning")
    require(len(schedules) == 24, "learning rows")
    idx = {(r["schedule"], r["seed_index"]): r for r in schedules}
    names = ["Balanced mix", "Grouped long blocks", "Dispersed short blocks", "Mixed tail"]
    accuracy = "new_material_accuracy_pct_IN"
    for name in names:
        for k in ["item_effect_mse", accuracy, "vs_mix_pp_IN"]:
            near(mean(float(idx[name, str(i)][k]) for i in range(1, 6)), idx[name, "mean"][k], name)
        for i in range(1, 6):
            r = idx[name, str(i)]
            near(float(r[accuracy]) - float(idx[names[0], str(i)][accuracy]), r["vs_mix_pp_IN"], "paired seed")
    effect = [float(idx[a, "mean"]["item_effect_mse"]) for a in names]
    near(round(100*(1-effect[1]/effect[0])), 38, "item effect reduction")
    near(round(float(idx[names[1], "mean"]["vs_mix_pp_IN"]), 2), -.16, "transfer difference")
    require(sum(float(idx[names[1], str(i)]["vs_mix_pp_IN"]) < 0 for i in range(1, 6)) == 4, "seed directions")
    rows = evidence.read("market")
    required = {(a, v, k) for a in ["Q", "Econ90"] for v in [.5, 1., 2.] for k in ["UG", "fee"]}
    require(len(rows) == 12 and {(r["strategy"], float(r["scale"]), r["measure"]) for r in rows} == required, "wallet rows")
    for r in rows:
        require(r["ref"] == "Solo" and r["env"] == "4" and int(r["n"]) == 4400, "market denominator")
        require(float(r["lo"]) <= float(r["estimate"]) <= float(r["hi"]), "archived interval")
    joint = [r for r in evidence.read("economic") if float(r["scale"]) == 1.]
    require(len(joint) == 1 and joint[0]["strategy"] == "Econ90" and joint[0]["ref"] == "Solo"
            and joint[0]["env"] == "4", "economic test")
    near(float(joint[0]["p_joint"]) * 4, joint[0]["explore_four"], "joint test correction")
    near(round(float(joint[0]["explore_four"]), 3), .058, "adjusted p")
    print("PASS | 36 shops | 108 listings | 30 contracts | 15 methods / 15 rows | 4,400 tasks")
    print("Pareto by mean fee | " + " -> ".join(r["method"] for r in front))
    print("PASS | 75 method-seed rows | 20 schedule-seed rows | 6 displayed wallet contrasts | 6 + 5 hypotheses")
    return board


if __name__ == "__main__":
    check()
