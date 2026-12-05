"""Load every dataset we hold into data model v1, check it, and report what is there.

python3 -I build_store.py out_dir report.json  cgmacros=/path lifesnaps=/path nhanes=/path pulse=/path

The store (out_dir) holds individual-level tables and stays out of the repository.
The report holds counts only.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import adapters
from schema import STREAMS, validate


def describe(t):
    o, e, c, s = t["observation"], t["event"], t["coverage"], t["source"]
    grade = o["source_id"].map(s.set_index("source_id")["grade"])
    timed = o[o["t_start"].notna()]
    rec = c[c["state"] == "recording"]
    span = (pd.to_datetime(rec["t_end"]) - pd.to_datetime(rec["t_start"])).dt.total_seconds() / 86400 if len(rec) else pd.Series(dtype=float)
    days = rec.assign(d=span).groupby(["what", "person_id"])["d"].sum().groupby("what").median().round(2)
    return {"people": int(t["person"]["person_id"].nunique()),
            "observations": int(len(o)),
            "by_kind": {k: int(v) for k, v in o["kind"].value_counts().items()},
            "by_source_grade": {k: int(v) for k, v in grade.value_counts().items()},
            "streams": int(o["stream"].nunique()),
            "streams_in_vocabulary": int(o["stream"].map(lambda x: x in STREAMS or x.startswith("mood.")).groupby(o["stream"]).first().sum()),
            "timed_observations": int(len(timed)),
            "untimed_observations": int(len(o) - len(timed)),
            "events": {k: int(v) for k, v in e["event_type"].value_counts().items()},
            "median_recorded_days_per_person": {k: float(v) for k, v in days.items()},
            "time_basis": {k: int(v) for k, v in o["time_basis"].value_counts().items()},
            "observations_with_a_quality_value": int(o["quality"].notna().sum()),
            "problems": [{"table": a, "problem": b, "count": n} for a, b, n in validate(t)]}


if __name__ == "__main__":
    out_dir, report_path = sys.argv[1], sys.argv[2]
    paths = dict(a.split("=", 1) for a in sys.argv[3:])
    os.makedirs(out_dir, exist_ok=True)
    report, parts = {}, {}
    for name in ("cgmacros", "lifesnaps", "nhanes", "pulse"):
        if name not in paths:
            continue
        t = getattr(adapters, name)(paths[name])
        report[name] = describe(t)
        for k, v in t.items():
            parts.setdefault(k, []).append(v)
        print(name, json.dumps({k: report[name][k] for k in ("people", "observations", "by_kind", "by_source_grade", "streams", "events")}), flush=True)
        for pr in report[name]["problems"]:
            print("   problem:", pr, flush=True)
    store = {k: pd.concat(v, ignore_index=True) for k, v in parts.items()}
    for k, v in store.items():
        v.to_csv(os.path.join(out_dir, k + ".csv.gz"), index=False)
    report["all"] = {"people": int(len(store["person"])), "observations": int(len(store["observation"])),
                     "events": int(len(store["event"])), "coverage_rows": int(len(store["coverage"])),
                     "sources": int(len(store["source"])), "streams": int(store["observation"]["stream"].nunique()),
                     "vocabulary_size": len(STREAMS)}
    json.dump(report, open(report_path, "w"), indent=1)
    print(json.dumps(report["all"]))
