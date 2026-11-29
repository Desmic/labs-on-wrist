"""Print the known-answer scoreboard.  python3 -I report.py results_known_full.json [results_known_small.json]"""
import json
import sys

for path in sys.argv[1:]:
    r = json.load(open(path))
    print(f"\n{path}  size {r['size']}")
    planted = found = clean = offered = 0
    for name, w in r["worlds"].items():
        n = len(w["runs"])
        miss = sum(len(x["missed"]) for x in w["runs"])
        false = sum(len(x["false_growth"]) for x in w["runs"])
        planted += n * len(w["planted"])
        found += n * len(w["planted"]) - miss
        offered += n * len(w["must_not_grow"])
        clean += n * len(w["must_not_grow"]) - false
        mean = lambda k: sum(x[k] or 0 for x in w["runs"]) / n
        print(f"  {name:32s} found {n * len(w['planted']) - miss}/{n * len(w['planted'])}  false {false}/{n * len(w['must_not_grow'])}"
              f"  exam {mean('exam_skill_seen_people'):.2f}  new people {mean('exam_skill_new_people'):.2f}"
              f"  free-form {mean('exam_skill_free_form'):.2f}  critic {mean('critic_leftover'):+.3f}  cover {mean('coverage_80'):.2f}"
              f"  axes {[x['axes_needed'] for x in w['runs']]}")
        for x in w["runs"]:
            if x["missed"] or x["false_growth"]:
                print("      ", x["champion"], "missed", x["missed"], "false", x["false_growth"])
    print(f"  total: planted mechanisms found {found}/{planted}; unplanted mechanisms correctly left out {clean}/{offered}")
