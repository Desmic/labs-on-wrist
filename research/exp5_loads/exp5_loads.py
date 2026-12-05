"""Experiment 5: do responses to different kinds of load share a personal trait?

Spec: research/specs/EXPERIMENTS_ROUND1.md (written before the data was opened).
Data: Wearable Device Dataset from Induced Stress and Structured Exercise Sessions (PhysioNet 1.0.1).

python3 -I exp5_loads.py /path/to/dataset-folder results.json

Windows, fixed from the published protocol timelines and the tag times alone, before any signal was read:

  stress    load = the timed mental arithmetic task (three minutes in both protocol versions)
            version 1: tags 5 to 6      version 2: tags 2 to 3
  cycling   load = the 80 rpm stage (present in both versions)
            version 1: tags 4 to 5      version 2: tags 3 to 4
            before = the last 60 seconds of the warm-up (ends at tag 1)
  sprints   load = each of the first three sprints
            version 1: tags 1-2, 3-4, 5-6      version 2: tags 2-3, 4-5, 6-7

  rise      load average minus the average of the 60 seconds before it (30 seconds before a sprint).
            For a sprint the load value is the highest 10-second average from its start to 30 seconds after its end.
  fall      heart rate at the end of the load minus heart rate 50 to 70 seconds after it. For cycling the end
            of the load is the start of the cool-down (version 1: tag 11, version 2: tag 6).
  resting   the lowest one-minute average heart rate in the session.

Departure from the spec, made before any signal was read: the first protocol version has no rest before
exercise, so "the preceding baseline" is the minute before the load in every session, not a rest period.

Only aggregate numbers are written out.
"""
import glob
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
N_BOOT = 2000
PAIRS = [("stress", "cycling"), ("cycling", "sprints"), ("stress", "sprints")]
FOLDER = {"stress": "STRESS", "cycling": "AEROBIC", "sprints": "ANAEROBIC"}
BAD_PULSE = {("stress", "f07")}                      # sensor covered: pulse and temperature invalid
PHASES = {"S": {"Baseline": (1, 2), "Stroop": (3, 4), "First Rest": (4, 5), "TMCT": (5, 6), "Second Rest": (6, 7),
                "Real Opinion": (7, 8), "Opposite Opinion": (9, 10), "Subtract": (11, 12)},
          "f": {"Baseline": (-180, 1), "TMCT": (2, 3), "First Rest": (3, 4), "Real Opinion": (4, 5),
                "Opposite Opinion": (6, 7), "Second Rest": (7, 8), "Subtract": (8, 9)}}


class Session:
    def __init__(self, path):
        self.sig = {}
        for name in ("HR", "EDA", "TEMP"):
            with open(os.path.join(path, name + ".csv")) as f:
                start = pd.to_datetime(f.readline().strip().split(",")[0])
                rate = float(f.readline().strip().split(",")[0])
                v = np.array([float(x) for x in f.read().split() if x], float)
            self.sig[name] = (start, rate, v)
        self.start = self.sig["EDA"][0]
        self.tags = [float((pd.to_datetime(l.strip()) - self.start).total_seconds())
                     for l in open(os.path.join(path, "tags.csv")) if l.strip()]
        try:
            ibi = pd.read_csv(os.path.join(path, "IBI.csv"), header=None, skiprows=1)
            self.ibi = ibi.values.astype(float)
        except Exception:
            self.ibi = np.zeros((0, 2))

    def tag(self, k):
        return self.tags[k - 1] if 1 <= k <= len(self.tags) else None

    def series(self, name):
        start, rate, v = self.sig[name]
        t = (start - self.start).total_seconds() + np.arange(len(v)) / rate
        return t, v

    def mean(self, name, a, b, need=0.6):
        if a is None or b is None or b <= a:
            return np.nan
        t, v = self.series(name)
        w = (t >= a) & (t < b)
        ok = w & np.isfinite(v) & ((v >= 30) & (v <= 220) if name == "HR" else True)
        rate = self.sig[name][1]
        return float(v[ok].mean()) if ok.sum() >= need * (b - a) * rate else np.nan

    def peak(self, name, a, b, secs=10):
        if a is None or b is None:
            return np.nan
        t, v = self.series(name)
        w = (t >= a) & (t < b)
        n = int(secs * self.sig[name][1])
        if w.sum() < n:
            return np.nan
        return float(pd.Series(v[w]).rolling(n).mean().max())

    def floor(self):
        t, v = self.series("HR")
        v = np.where((v >= 30) & (v <= 220), v, np.nan)
        return float(pd.Series(v).rolling(60, min_periods=45).mean().min())

    def beats(self, a, b):
        if a is None or b is None or not len(self.ibi):
            return 0.0
        w = (self.ibi[:, 0] >= a) & (self.ibi[:, 0] < b)
        return float(min(1.0, self.ibi[w, 1].sum() / (b - a)))


def still_window(kind, ver, s):
    """A period of sitting still in each session: the stress baseline, or the final rest after exercise."""
    if kind == "stress":
        return (s.tag(1), s.tag(2)) if ver == "S" else ((s.tag(1) - 180, s.tag(1)) if s.tag(1) else (None, None))
    if kind == "cycling":
        if ver == "S":
            return (s.tag(12), s.tag(12) + 120) if len(s.tags) == 12 else (None, None)
        return (s.tag(7), s.tag(8)) if len(s.tags) == 8 else (None, None)
    if ver == "S":
        return (s.tag(7), s.tag(7) + 120) if len(s.tags) == 7 else (None, None)
    return (s.tag(10), s.tag(11)) if len(s.tags) == 11 else (None, None)


def responses(kind, ver, s):
    out = {"resting": s.floor()}
    a0, b0 = still_window(kind, ver, s)
    out["still_beat_coverage"] = s.beats(a0, b0) if a0 is not None else np.nan
    if a0 is not None and len(s.ibi):
        w = (s.ibi[:, 0] >= a0) & (s.ibi[:, 0] < b0) & (s.ibi[:, 1] > 0.3) & (s.ibi[:, 1] < 2.0)
        out["still_hr"] = float(60 / np.median(s.ibi[w, 1])) if w.sum() >= 30 else np.nan
    else:
        out["still_hr"] = np.nan
    if kind in ("stress", "cycling"):
        if kind == "stress":
            a, b = (s.tag(5), s.tag(6)) if ver == "S" else (s.tag(2), s.tag(3))
            pre_end, cool = a, b
        else:
            a, b = (s.tag(4), s.tag(5)) if ver == "S" else (s.tag(3), s.tag(4))
            pre_end = s.tag(1)
            n_full = 12 if ver == "S" else 8
            cool = (s.tag(11) if ver == "S" else s.tag(6)) if len(s.tags) == n_full else None
        if a is None or b is None or pre_end is None:
            return out
        pre = (pre_end - 60, pre_end)
        out["hr_rise"] = s.mean("HR", a, b) - s.mean("HR", *pre)
        out["eda_rise"] = s.mean("EDA", a, b) - s.mean("EDA", *pre)
        out["temp_change"] = s.mean("TEMP", a, b) - s.mean("TEMP", *pre)
        out["beat_coverage"] = s.beats(a, b)
        if cool is not None:
            out["hr_fall"] = s.mean("HR", cool - 30, cool) - s.mean("HR", cool + 50, cool + 70)
    else:
        pairs = [(1, 2), (3, 4), (5, 6)] if ver == "S" else [(2, 3), (4, 5), (6, 7)]
        rows = []
        for i, j in pairs:
            a, b = s.tag(i), s.tag(j)
            if a is None or b is None or not (10 <= b - a <= 90):
                continue
            pre_hr, pk = s.mean("HR", a - 30, a), s.peak("HR", a, b + 30)
            rows.append({"hr_rise": pk - pre_hr, "hr_fall": pk - s.mean("HR", b + 50, b + 70),
                         "eda_rise": s.peak("EDA", a, b + 60) - s.mean("EDA", a - 30, a),
                         "temp_change": s.mean("TEMP", b, b + 60) - s.mean("TEMP", a - 30, a),
                         "beat_coverage": s.beats(a, b + 30)})
        if len(rows) >= 2:
            out.update(pd.DataFrame(rows).mean().to_dict())
    return out


def load(root):
    rows, phases = [], []
    for kind, folder in FOLDER.items():
        seen = set()
        for path in sorted(glob.glob(os.path.join(root, "Wearable_Dataset", folder, "*"))):
            name = os.path.basename(path)
            who = name.split("_")[0]
            ver = who[0]
            s = Session(path)
            if who in seen or (name.endswith("_a") and kind == "stress") or (name.endswith("_b") and kind != "stress"):
                continue                               # one file per person: the part that holds the load
            r = responses(kind, ver, s)
            if (kind, who) in BAD_PULSE:
                for k in ("hr_rise", "hr_fall", "temp_change", "resting", "beat_coverage", "still_hr"):
                    r[k] = np.nan
            if "hr_rise" not in r and "eda_rise" not in r:
                continue
            seen.add(who)
            rows.append({"person": who, "version": ver, "kind": kind, **r})
            if kind == "stress":
                for ph, (i, j) in PHASES[ver].items():
                    b = s.tag(j)
                    a = s.tag(i) if i > 0 else (b + i if b is not None else None)
                    bad = (kind, who) in BAD_PULSE
                    phases.append({"person": who, "phase": ph, "hr": np.nan if bad else s.mean("HR", a, b, need=0.5),
                                   "eda": s.mean("EDA", a, b, need=0.5)})
    d = pd.DataFrame(rows)
    for col in ("hr_rise", "hr_fall", "eda_rise", "temp_change", "resting", "still_hr"):
        d[col + "_z"] = d.groupby(["kind", "version"])[col].transform(lambda x: (x - x.mean()) / x.std())
    return d, pd.DataFrame(phases)


def spearman(a, b):
    return float(pd.Series(a).corr(pd.Series(b), method="spearman"))


def pair(d, col, k1, k2, rng):
    w = d.pivot(index="person", columns="kind", values=col + "_z")
    if k1 not in w or k2 not in w:
        return {"n": 0}
    w = w[[k1, k2]].dropna()
    x, y = w[k1].values, w[k2].values
    if len(w) < 8:
        return {"n": int(len(w))}
    boots = [spearman(x[i], y[i]) for i in rng.integers(0, len(w), (N_BOOT, len(w)))]
    return {"n": int(len(w)), "corr": round(spearman(x, y), 3),
            "interval": [round(float(np.nanpercentile(boots, 2.5)), 3), round(float(np.nanpercentile(boots, 97.5)), 3)]}


def directions(d, cols, rng, perms=1000):
    wide = pd.concat([d.pivot(index="person", columns="kind", values=c + "_z").add_prefix(c + " ") for c in cols], axis=1).dropna()
    X = wide.rank().values
    real = np.sort(np.linalg.eigvalsh(np.corrcoef(X, rowvar=False)))[::-1]
    null = np.zeros((perms, X.shape[1]))
    for p in range(perms):
        Xp = np.column_stack([rng.permutation(X[:, j]) for j in range(X.shape[1])])
        null[p] = np.sort(np.linalg.eigvalsh(np.corrcoef(Xp, rowvar=False)))[::-1]
    thr = np.percentile(null, 95, axis=0)
    k = 0
    while k < len(real) and real[k] > thr[k]:
        k += 1
    return {"people": int(len(wide)), "columns": list(wide.columns), "directions_above_chance": int(k),
            "share_first": round(float(real[0] / len(real)), 3), "share_first_by_chance_95": round(float(thr[0] / len(real)), 3),
            "eigenvalues": [round(float(v), 2) for v in real[:4]]}


def main(root, out_path):
    rng = np.random.default_rng(5)
    d, ph = load(root)
    res = {"sessions_used": {k: {"with_heart_rate_rise": int(g.hr_rise.notna().sum()), "with_skin_conductance_rise": int(g.eda_rise.notna().sum()),
                                 "with_heart_rate_fall": int(g.hr_fall.notna().sum()),
                                 "median_share_of_load_with_detected_beats": round(float(g.beat_coverage.median()), 2)}
                             for k, g in d.groupby("kind")},
           "people": int(d.person.nunique()),
           "typical_response": {k: {c: [round(float(g[c].median()), 2), round(float(g[c].quantile(.25)), 2), round(float(g[c].quantile(.75)), 2)]
                                    for c in ("hr_rise", "hr_fall", "eda_rise", "temp_change", "resting")} for k, g in d.groupby("kind")}}
    name = lambda a, b: f"{a} with {b}"
    res["primary_heart_rate_rise"] = {name(a, b): pair(d, "hr_rise", a, b, rng) for a, b in PAIRS}
    res["resting_heart_rate"] = {name(a, b): pair(d, "resting", a, b, rng) for a, b in PAIRS}
    res["skin_conductance_rise"] = {name(a, b): pair(d, "eda_rise", a, b, rng) for a, b in PAIRS}
    res["heart_rate_fall"] = {name(a, b): pair(d, "hr_fall", a, b, rng) for a, b in PAIRS}
    res["skin_temperature_change"] = {name(a, b): pair(d, "temp_change", a, b, rng) for a, b in PAIRS}
    med = lambda block: round(float(np.median([v["corr"] for v in res[block].values() if "corr" in v])), 3)
    res["median_of_pairs"] = {b: med(b) for b in ("primary_heart_rate_rise", "resting_heart_rate", "skin_conductance_rise",
                                                  "heart_rate_fall", "skin_temperature_change")}
    res["shared_directions"] = {"heart rise, heart fall, skin conductance rise": directions(d, ["hr_rise", "hr_fall", "eda_rise"], rng),
                                "heart rise and skin conductance rise": directions(d, ["hr_rise", "eda_rise"], rng)}
    same = {}
    for k, g in d.groupby("kind"):
        g = g.dropna(subset=["hr_rise_z", "eda_rise_z"])
        same[k] = {"n": int(len(g)), "share_explained": round(spearman(g.hr_rise_z.values, g.eda_rise_z.values) ** 2, 3),
                   "corr": round(spearman(g.hr_rise_z.values, g.eda_rise_z.values), 3)}
    res["skin_conductance_explained_by_heart_rate_same_session"] = {**same, "median_share": round(float(np.median([v["share_explained"] for v in same.values()])), 3)}

    # self-rated stress against signals, across the phases of each person's stress session
    sl = pd.concat([pd.read_csv(os.path.join(root, f)).rename(columns={"Unnamed: 0": "person"}).melt("person", var_name="phase", value_name="stress")
                    for f in ("Stress_Level_v1.csv", "Stress_Level_v2.csv")])
    sl["stress"] = pd.to_numeric(sl.stress, errors="coerce")
    m = ph.merge(sl, on=["person", "phase"]).dropna(subset=["stress"])
    rows = []
    for who, g in m.groupby("person"):
        r = {}
        for c in ("hr", "eda"):
            gg = g.dropna(subset=[c])
            r[c] = spearman(gg[c].values, gg.stress.values) if len(gg) >= 5 and gg.stress.nunique() > 1 else np.nan
        rows.append(r)
    w = pd.DataFrame(rows)
    res["self_rated_stress_within_person"] = {
        c: {"people": int(w[c].notna().sum()), "median_corr": round(float(w[c].median()), 3),
            "quartiles": [round(float(w[c].quantile(.25)), 3), round(float(w[c].quantile(.75)), 3)],
            "share_positive": round(float((w[c] > 0).mean()), 2)} for c in ("hr", "eda")}
    # sensitivity: sessions where beats were detected in at least half of the load
    good = d.copy()
    good.loc[good.beat_coverage < 0.5, "hr_rise_z"] = np.nan
    res["sensitivity_good_pulse_only"] = {name(a, b): pair(good, "hr_rise", a, b, rng) for a, b in PAIRS}
    # exploratory, added after the planned analysis: does the wristband repeat when the wrist is still?
    res["exploratory_heart_rate_while_still"] = {
        "what": "heart rate from detected beats while sitting still: stress baseline, and the final rest after exercise",
        "median_share_of_window_with_detected_beats": {k: round(float(g.still_beat_coverage.median()), 2) for k, g in d.groupby("kind")},
        "sessions_with_a_value": {k: int(g.still_hr.notna().sum()) for k, g in d.groupby("kind")},
        "pairs": {name(a, b): pair(d, "still_hr", a, b, rng) for a, b in PAIRS}}
    json.dump(res, open(out_path, "w"), indent=1)
    print(json.dumps({k: res[k] for k in ("exploratory_heart_rate_while_still",)}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
