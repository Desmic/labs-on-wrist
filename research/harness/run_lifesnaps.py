"""Grow a model on LifeSnaps nights, several times, each time hiding a different quarter of the people.

python3 -I run_lifesnaps.py /path/to/rais_anonymized results_lifesnaps.json [runs=6]
A piece counts as part of the converged model only if it is grown in at least two thirds of the runs.
"""
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import COMPONENTS, FAMILIES, Arena, summary
from species import SPECIES
from worlds import lifesnaps

world = lifesnaps(sys.argv[1])
runs = int(sys.argv[3]) if len(sys.argv) > 3 else 6
out = {"people": int(world["Y"].shape[0]), "streams": world["streams"], "runs": []}
for seed in range(runs):
    arena = Arena(world, seed=seed)
    res = arena.run()
    s = summary(res)
    s["exam_skill_per_stream"] = res["exam_skill_per_stream"]
    s["skill_by_axes"] = res["skill_by_axes"]
    for name, fn in SPECIES.items():
        s["exam_skill_" + name] = round(arena.skill(fn(arena), arena.E, arena.groupA), 4)
    # what each family was worth the last time it was offered and turned down, or when it was taken
    offers = {}
    for row in res["ledger"]:
        if row["move"] == "add":
            fam = COMPONENTS[row["pieces"][0]][0]
            if row["accepted"] or fam not in offers or not offers[fam]["accepted"]:
                best = offers.get(fam)
                if row["accepted"] or best is None or row["round"] > best["round"] or row["gain"] > best["gain"]:
                    offers[fam] = {"round": row["round"], "piece": row["pieces"][0], "gain": row["gain"],
                                   "prob": row["prob"], "accepted": row["accepted"]}
    s["offers"] = offers
    s["ledger"] = res["ledger"]
    out["runs"].append(s)
    print(seed, s["champion"], "select", s["selection_skill"], "exam", s["exam_skill_seen_people"],
          "new", s["exam_skill_new_people"], "free", s["exam_skill_free_form"], "memory", s["exam_skill_memory"],
          "yesterday", s["exam_skill_yesterday"], "axes", s["axes_needed"], "critic", s["critic_leftover"],
          "cover", s["coverage_80"], flush=True)
fam = Counter(f for r in out["runs"] for f in r["families"])
out["family_frequency"] = {f: round(fam.get(f, 0) / runs, 2) for f in FAMILIES}
out["converged_families"] = [f for f in FAMILIES if fam.get(f, 0) / runs >= 2 / 3]
mean = lambda k: round(sum(r[k] for r in out["runs"]) / runs, 4)
out["mean"] = {k: mean(k) for k in ("selection_skill", "exam_skill_seen_people", "exam_skill_new_people",
                                    "exam_skill_free_form", "exam_skill_memory", "exam_skill_yesterday",
                                    "critic_leftover", "coverage_80", "axes_needed")}
out["mean_exam_skill_per_stream"] = {n: round(sum(r["exam_skill_per_stream"][n] for r in out["runs"]) / runs, 3)
                                     for n in world["streams"]}
print(json.dumps({k: out[k] for k in ("family_frequency", "converged_families", "mean", "mean_exam_skill_per_stream")}, indent=1))
json.dump(out, open(sys.argv[2], "w"), indent=1)
