"""The improvement loop for the harness itself.

Two papers from Google Research shape it.

"Regularized Recursive Self-Improvement" (arXiv 2609.24972): an optimiser that edits a harness against a
fixed benchmark overfits that benchmark. The cures are on two sides. On the proposal side: few edits at a
time, an evidence ledger, pruning. On the selection side: screen for leakage, accept only above a measured
noise floor, and charge for cost.

"Self-Improvement Memory Enables Continual Recursive Self-Improvement" (arXiv 2611.18856): keep a memory
grouped by root-cause hypothesis, where every attempt carries the change, the reason, the outcome
predicted before evaluation, the outcome observed and where it happened; carry it to the next benchmark.

One round of the loop:

  1 diagnose   read a finished run for symptoms (this file)
  2 propose    each symptom becomes a root-cause hypothesis and a proposed change, stored as open
  3 predict    write what the change will do, with numbers, and commit it (memory.predict / predict_value)
  4 check      prove on invented worlds that the change finds what is planted and nothing else
  5 run        run it on the real world; several runs, each hiding different people
  6 record     outcomes go into the memory from the results file; a failed prediction stays on record

python3 -I improve.py results.json "world name"      # steps 1 and 2
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import memory as M

RENT = 0.002


def diagnose(res):
    m = res["mean"]
    fam = res.get("family_frequency", {})
    out = []
    add = lambda rc, ev, change: out.append({"root_cause": rc, "evidence": ev, "change": change})
    cov, c50, c95 = m.get("coverage_80"), m.get("coverage_50"), m.get("coverage_95")
    if cov is not None and abs(cov - 0.80) > 0.03:
        ev = {"coverage_50": c50, "coverage_80": cov, "coverage_95": c95}
        if cov > 0.80 and c95 is not None and c95 < 0.95:
            # too many results near the centre and too many far out: the shape is wrong, not the size
            add("Forecast errors have heavier tails than a bell curve", ev,
                "offer a piece that gives the forecast heavier tails, with the weight fitted on calibration events")
        elif cov > 0.80:
            # intervals too wide at every level: the spread itself is too large on the exam
            add("Errors are smaller in the exam period than in the calibration period", ev,
                "compare outcome variance and error size across the learn, select and exam periods; if they fall with time, "
                "offer a piece that lets the spread follow time in study")
        else:
            add("Errors are larger in the exam period than in the calibration period", ev,
                "offer a piece that widens the spread with time since the last calibration event")
    if m.get("critic_leftover", 0) > 0.02:
        add("The errors still hold structure the named pieces cannot express", {"critic_leftover": m["critic_leftover"]},
            "read what the critic uses, and write a named piece for the strongest pattern")
    gap = m["selection_nats"] - m["exam_nats"]
    if gap > 0.03:
        add("Pieces are being fitted to the selection events", {"selection_nats": m["selection_nats"], "exam_nats": m["exam_nats"]},
            "raise the rent, or require the gain on two separate halves of the selection events")
    if m["exam_nats"] > 0 and m["exam_new_people_nats"] < 0.8 * m["exam_nats"]:
        add("The shared model does not carry to new people", {"exam_nats": m["exam_nats"], "exam_new_people_nats": m["exam_new_people_nats"]},
            "check which shared pieces lose their gain on hidden people, and offer them with stronger shrinkage")
    for key, what in (("placebo_gain_95", "event-level"), ("placebo_gain_95_person_level", "person-level")):
        if m.get(key, 0) > RENT:
            add(f"The rent is below the gain a meaningless {what} piece shows by luck", {key: m[key], "rent": RENT},
                "charge the measured floor (done within a run from round 3) and re-examine earlier acceptances of such pieces")
    if m["free_form_nats"] > m["exam_nats"] + 0.01:
        add("A free-form model finds something the named pieces miss", {"free_form_nats": m["free_form_nats"], "exam_nats": m["exam_nats"]},
            "compare errors of the two species event by event to locate where the free-form model wins")
    for f, share in fam.items():
        if 1 / 3 < share < 2 / 3:
            add(f"The evidence for '{f}' depends on which people are hidden", {"grown_in_share_of_runs": share},
                "do not adopt; test it again when a second dataset of the same kind is available")
    return out


if __name__ == "__main__":
    res, world = json.load(open(sys.argv[1])), sys.argv[2]
    mem = M.load()
    found = diagnose(res)
    for f in found:
        M.propose(mem, f["root_cause"], f["evidence"], f["change"], world)
    M.save(mem)
    print(json.dumps(found, indent=1))
