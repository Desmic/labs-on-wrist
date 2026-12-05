"""Does the harness grow what was planted, and nothing else?

python3 -I run_known.py results_known.json [seeds=3] [size=full|small]
"small" shrinks each world to the size of the LifeSnaps night data (33 people, 70 days, 40% missing),
to show what the harness can and cannot detect with that much data.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness import Arena, summary
from worlds import KNOWN, make

seeds = int(sys.argv[2]) if len(sys.argv) > 2 else 3
size = sys.argv[3] if len(sys.argv) > 3 else "full"
shape = dict(P=60, T=240) if size == "full" else dict(P=33, T=70, missing=0.4)
out = {"size": shape, "worlds": {}}
for name, (knobs, must, never) in KNOWN.items():
    runs = []
    for seed in range(seeds):
        t = time.time()
        res = Arena(make(knobs, seed, **shape), seed=seed).run()
        s = summary(res)
        s["missed"] = [f for f in must if f not in s["families"]]
        s["false_growth"] = [f for f in never if f in s["families"]]
        s["seconds"] = round(time.time() - t, 1)
        runs.append(s)
        print(name, seed, s["champion"], "missed", s["missed"], "false", s["false_growth"],
              "exam", s["exam_skill_seen_people"], s["exam_skill_new_people"], "free", s["exam_skill_free_form"],
              "axes", s["axes_needed"], "critic", s["critic_leftover"], "cover", s["coverage_80"], s["seconds"], flush=True)
    out["worlds"][name] = {"planted": must, "must_not_grow": never, "runs": runs}
json.dump(out, open(sys.argv[1], "w"), indent=1)
