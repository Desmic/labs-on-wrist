"""Does the memory help the harness read a small dataset?

The claim under test comes from the self-improvement memory paper: carrying a record of past attempts
and their outcomes into a new setting beats starting cold. Here the past setting is a large study of
one kind of body (a full-size known-answer world) and the new setting is a small study of the same kind.

Three conditions on each small world, with seeds the large study never saw:
  cold          every piece needs the same evidence (gain positive in 90% of resamples)
  right memory  families grown in the large study of the SAME kind of world need 80%; families never
                grown there need 95%
  wrong memory  the same rule, but with the record of a DIFFERENT kind of world

python3 -I run_memory_test.py results_events_known_full.json out.json [seeds=6] [size=pulse]
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from events import PIECES, EventArena, summary
from run_events import SIZES
from worlds_events import KNOWN, make


def prior_from(world_result, easier=0.80, harder=0.95):
    runs = world_result["runs"]
    out = {}
    for piece, (family, _, _) in PIECES.items():
        share = sum(family in r["families"] for r in runs) / len(runs)
        out[piece] = easier if share >= 2 / 3 else harder if share == 0 else 0.90
    return out


def main(full_path, out_path, seeds, size):
    full = json.load(open(full_path))["worlds"]
    names = list(KNOWN)
    out = {"size": SIZES[size], "seeds": seeds, "worlds": {}, "totals": {}}
    tot = {c: {"missed": 0, "planted": 0, "false": 0, "unplanted": 0, "exam_nats": 0.0, "runs": 0}
           for c in ("cold", "right memory", "wrong memory")}
    for i, name in enumerate(names):
        knobs, must, never = KNOWN[name]
        wrong = names[(i + 3) % len(names)]                      # a different kind of world
        priors = {"cold": None, "right memory": prior_from(full[name]), "wrong memory": prior_from(full[wrong])}
        res = {}
        for cond, prior in priors.items():
            rows = []
            for seed in range(100, 100 + seeds):
                s = summary(EventArena(make(knobs, seed, **SIZES[size]), seed=seed, prior=prior).run())
                missed = [f for f in must if f not in s["families"]]
                false = [f for f in never if f in s["families"]]
                rows.append({"champion": s["champion"], "missed": missed, "false_growth": false,
                             "exam_nats": s["exam_seen_people"]["nats_gained"]})
                t = tot[cond]
                t["missed"] += len(missed); t["planted"] += len(must)
                t["false"] += len(false); t["unplanted"] += len(never)
                t["exam_nats"] += s["exam_seen_people"]["nats_gained"]; t["runs"] += 1
            res[cond] = rows
            print(name[:2], cond, "missed", sum(len(r["missed"]) for r in rows), "false", sum(len(r["false_growth"]) for r in rows),
                  "exam", round(sum(r["exam_nats"] for r in rows) / len(rows), 4), flush=True)
        out["worlds"][name] = {"wrong_memory_from": wrong, "results": res}
    for cond, t in tot.items():
        out["totals"][cond] = {"missed": f"{t['missed']} of {t['planted']}", "false_growth": f"{t['false']} of {t['unplanted']}",
                               "mean_exam_nats": round(t["exam_nats"] / t["runs"], 4)}
    print(json.dumps(out["totals"], indent=1))
    json.dump(out, open(out_path, "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 6, sys.argv[4] if len(sys.argv) > 4 else "pulse")
