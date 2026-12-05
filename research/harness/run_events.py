"""Run the event harness.

python3 -I run_events.py known out.json [seeds=4] [size=full|cgmacros|pulse]
python3 -I run_events.py cgmacros /path/to/CGMacros out.json [runs=6]
python3 -I run_events.py pulse /path/to/volunteers_events out.json [runs=6]

On real or simulated-body data the loop is repeated with a different quarter of the people hidden each
time; a family counts as part of the converged model only if it is grown in at least two thirds of runs.
"""
import json
import os
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from events import FAMILIES, PIECES, EventArena, summary
from worlds_events import KNOWN, bigideas, cgmacros, make, pulse

SIZES = {"full": dict(P=60, E=40), "cgmacros": dict(P=44, E=33), "pulse": dict(P=32, E=8), "bigideas": dict(P=15, E=33)}


def known(out_path, seeds, size, prior=None):
    out = {"size": SIZES[size], "worlds": {}}
    for name, (knobs, must, never) in KNOWN.items():
        runs = []
        for seed in range(seeds):
            t = time.time()
            s = summary(EventArena(make(knobs, seed, **SIZES[size]), seed=seed, prior=prior).run())
            s["missed"] = [f for f in must if f not in s["families"]]
            s["false_growth"] = [f for f in never if f in s["families"]]
            s["seconds"] = round(time.time() - t, 1)
            runs.append(s)
            print(name[:2], seed, s["champion"], "missed", s["missed"], "false", s["false_growth"],
                  "exam", s["exam_seen_people"]["nats_gained"], "new", s["exam_new_people"]["nats_gained"],
                  "free", s["exam_free_form"]["nats_gained"], "cover", s["coverage_80"],
                  "critic", s["critic_leftover"], "floor", s["noise_floor"]["event"]["gain_95"], s["noise_floor"]["person"]["gain_95"], s["seconds"], flush=True)
        out["worlds"][name] = {"planted": must, "must_not_grow": never, "runs": runs}
    def tot(key, field):
        return [sum(len(r[key]) for w in out["worlds"].values() for r in w["runs"]),
                sum(len(w[field]) * len(w["runs"]) for w in out["worlds"].values())]
    out["missed_of_planted"], out["false_of_unplanted"] = tot("missed", "planted"), tot("false_growth", "must_not_grow")
    every = [r for w in out["worlds"].values() for r in w["runs"]]
    bell = [r for k, w in out["worlds"].items() if "heavy" not in k for r in w["runs"]]
    out["coverage_80_bell_curve_worlds"] = round(sum(r["coverage_80"] for r in bell) / len(bell), 3)
    out["noise_floor"] = {c: {"mean_gain_95": round(sum(r["noise_floor"][c]["gain_95"] for r in every) / len(every), 5),
                              "largest_gain": round(max(r["noise_floor"][c]["gain_max"] for r in every), 5),
                              "runs_where_floor_exceeded_rent": sum(r["noise_floor"][c]["gain_95"] > 0.002 for r in every),
                              "runs": len(every)} for c in ("event", "person")}
    print("missed of planted", out["missed_of_planted"], " false of unplanted", out["false_of_unplanted"])
    if out_path:
        json.dump(out, open(out_path, "w"), indent=1)
    return out


def real(world, out_path, runs):
    out = {"people": int(len(set(world["person"].tolist()))), "events": int(len(world["person"])),
           "channels": world["channels"], "runs": []}
    for seed in range(runs):
        arena = EventArena(world, seed=seed)
        res = arena.run()
        s = summary(res)
        offers = {}
        for row in res["ledger"]:
            if row["move"] == "add":
                fam = PIECES[row["pieces"][0]][0]
                best = offers.get(fam)
                if best is None or row["accepted"] or (not best["accepted"] and row["gain"] > best["gain"]):
                    offers[fam] = {"piece": row["pieces"][0], "gain": row["gain"], "prob": row["prob"],
                                   "accepted": row["accepted"]}
        s["offers"] = offers
        s["ledger"] = res["ledger"]
        out["runs"].append(s)
        print(seed, s["champion"], "select", s["selection"], "exam", s["exam_seen_people"], "new", s["exam_new_people"],
              "free", s["exam_free_form"]["nats_gained"], "cover", s["coverage_80"], "critic", s["critic_leftover"], flush=True)
    fam = Counter(f for r in out["runs"] for f in r["families"])
    out["family_frequency"] = {f: round(fam.get(f, 0) / runs, 2) for f in FAMILIES}
    out["converged_families"] = [f for f in FAMILIES if fam.get(f, 0) / runs >= 2 / 3]
    mean = lambda f: round(sum(f(r) for r in out["runs"]) / runs, 4)
    out["mean"] = {"selection_nats": mean(lambda r: r["selection"]["nats_gained"]),
                   "exam_nats": mean(lambda r: r["exam_seen_people"]["nats_gained"]),
                   "exam_skill": mean(lambda r: r["exam_seen_people"]["skill"]),
                   "exam_new_people_nats": mean(lambda r: r["exam_new_people"]["nats_gained"]),
                   "exam_new_people_skill": mean(lambda r: r["exam_new_people"]["skill"]),
                   "free_form_nats": mean(lambda r: r["exam_free_form"]["nats_gained"]),
                   "free_form_skill": mean(lambda r: r["exam_free_form"]["skill"]),
                   "coverage_80": mean(lambda r: r["coverage_80"]), "coverage_50": mean(lambda r: r["coverage_50"]),
                   "coverage_95": mean(lambda r: r["coverage_95"]),
                   "critic_leftover": mean(lambda r: r["critic_leftover"]),
                   "placebo_gain_95": round(sum(r["noise_floor"]["event"]["gain_95"] for r in out["runs"]) / runs, 5),
                   "placebo_gain_max": round(max(r["noise_floor"]["event"]["gain_max"] for r in out["runs"]), 5),
                   "placebo_gain_95_person_level": round(sum(r["noise_floor"]["person"]["gain_95"] for r in out["runs"]) / runs, 5),
                   "placebo_gain_max_person_level": round(max(r["noise_floor"]["person"]["gain_max"] for r in out["runs"]), 5)}
    out["mean_exam_skill_per_channel"] = {c: round(sum((r["exam_skill_per_channel"][c] or 0) for r in out["runs"]) / runs, 3)
                                          for c in world["channels"]}
    forms = out["runs"][0]["personal_level_forms"]
    out["mean_personal_level_forms"] = {k: {s: round(sum(r["personal_level_forms"][k][s] for r in out["runs"]) / runs, 4)
                                            for s in ("select", "exam")} for k in forms}
    print(json.dumps({k: out[k] for k in ("family_frequency", "converged_families", "mean",
                                          "mean_exam_skill_per_channel", "mean_personal_level_forms")}, indent=1))
    json.dump(out, open(out_path, "w"), indent=1)
    return out


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "known":
        known(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 4, sys.argv[4] if len(sys.argv) > 4 else "full")
    elif mode == "cgmacros":
        real(cgmacros(sys.argv[2]), sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 6)
    elif mode == "bigideas":
        real(bigideas(sys.argv[2]), sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 6)
    elif mode == "pulse":
        real(pulse(sys.argv[2]), sys.argv[3], int(sys.argv[4]) if len(sys.argv) > 4 else 6)
