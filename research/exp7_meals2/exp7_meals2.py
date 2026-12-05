"""Experiment 7: a second meal world.

Spec: research/specs/EXPERIMENTS_ROUND1.md (written before the data was opened).
Data: BIG IDEAs Lab Glycemic Variability and Wearable Device Data (PhysioNet 1.1.3). Not in this repository.
Files used: Dexcom, Food_Log and HR per person, and Demographics.csv.

python3 -I exp7_meals2.py /path/to/dataset-folder results.json

Definitions, fixed from the food logs alone before any glucose value was read:

  meal                 all food-log lines of one person that share a start time
  standard breakfast   a meal starting between 05:00 and 11:00 with a line that says "standard breakfast",
                       "frosted flake(s)" or "corn flakes" / "cornflakes" (the study's cereal-and-milk breakfast)
  rise                 mean glucose over the two hours after the start, minus the mean of the 15 minutes before
  peak                 highest glucose in those two hours, minus the same baseline
  usable               at least 20 of 24 readings after, at least 2 before, and no other meal with 15 g of
                       carbohydrate or more starting inside the two hours

Only aggregate numbers are written out.
"""
import glob
import json
import os
import re
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
N_BOOT = 2000
COLS = ["date", "time", "time_begin", "time_end", "logged_food", "amount", "unit", "searched_food",
        "calorie", "total_carb", "dietary_fiber", "sugar", "protein", "total_fat"]
COLS_003 = ["date", "time", "time_begin", "logged_food", "amount", "unit", "searched_food", "calorie", "total_carb", "sugar", "protein"]
STANDARD = re.compile(r"standard breakfast|frosted flake|corn ?flake", re.I)


def food_log(path, pid, merge_minutes=0):
    if pid == 3:                                       # this file has no header row and fewer columns
        d = pd.read_csv(path, header=None, names=COLS_003)
    else:
        d = pd.read_csv(path)
        d.columns = COLS[:len(d.columns)]
    d["t"] = pd.to_datetime(d.time_begin, errors="coerce")
    d = d.dropna(subset=["t"])
    for c in ("calorie", "total_carb", "dietary_fiber", "protein", "total_fat"):
        d[c] = pd.to_numeric(d[c], errors="coerce") if c in d else np.nan
    d["standard"] = d.logged_food.astype(str).str.contains(STANDARD)
    if merge_minutes:                                  # sensitivity: lines within this many minutes are one meal
        d = d.sort_values("t")
        start, key = None, []
        for t in d.t:
            if start is None or (t - start).total_seconds() > merge_minutes * 60:
                start = t
            key.append(start)
        d["t"] = key
    g = d.groupby("t")
    m = g.agg(carbs=("total_carb", lambda x: x.sum(min_count=1)), protein=("protein", lambda x: x.sum(min_count=1)),
              fat=("total_fat", lambda x: x.sum(min_count=1)), fiber=("dietary_fiber", lambda x: x.sum(min_count=1)),
              calories=("calorie", lambda x: x.sum(min_count=1)), items=("logged_food", "size"),
              standard=("standard", "any")).reset_index()
    hour = m.t.dt.hour + m.t.dt.minute / 60
    m["standard"] = m.standard & (hour >= 5) & (hour < 11)
    m["breakfast"] = (hour >= 5) & (hour < 11)
    return m


def load(root, merge_minutes=0):
    demo = pd.read_csv(os.path.join(root, "Demographics.csv"), encoding="utf-8-sig")
    rows = []
    for folder in sorted(glob.glob(os.path.join(root, "[0-9][0-9][0-9]"))):
        pid = int(os.path.basename(folder))
        dex = pd.read_csv(glob.glob(folder + "/Dexcom_*.csv")[0])
        dex = dex[dex["Event Type"] == "EGV"]
        g = pd.Series(pd.to_numeric(dex["Glucose Value (mg/dL)"], errors="coerce").values,
                      index=pd.to_datetime(dex.iloc[:, 1])).dropna().sort_index()
        g = g[~g.index.duplicated()]
        hr = None
        hp = glob.glob(folder + "/HR_*.csv")
        if hp:
            h = pd.read_csv(hp[0])
            h.columns = ["t", "hr"]
            fmt = "%m/%d/%y %H:%M" if "/" in str(h.t.iloc[0]) else "%Y-%m-%d %H:%M:%S"      # one file differs
            hr = h.groupby(pd.to_datetime(h.t, format=fmt, errors="coerce").dt.floor("min")).hr.mean()   # one value a minute
        meals = food_log(glob.glob(folder + "/Food_Log_*.csv")[0], pid, merge_minutes).sort_values("t")
        b = demo[demo.ID == pid].iloc[0]
        times = meals.t.values
        t_first = g.index.min()
        win = lambda s, a, bb: s[(s.index > a) & (s.index <= bb)]
        for i, r in meals.iterrows():
            t = r.t
            later = meals[(meals.t > t) & (meals.t <= t + pd.Timedelta(minutes=120))]
            if (later.carbs.fillna(0) >= 15).any():
                continue
            pre, post = win(g, t - pd.Timedelta(minutes=16), t), win(g, t, t + pd.Timedelta(minutes=120))
            if len(pre) < 2 or len(post) < 20:
                continue
            base = pre.mean()
            h3 = win(g, t - pd.Timedelta(minutes=180), t)
            earlier = meals.t[meals.t < t]
            row = dict(pid=pid, minute=(t - t_first).total_seconds() / 60, standard=bool(r.standard), breakfast=bool(r.breakfast),
                       carbs=r.carbs, protein=r.protein, fat=r.fat, fiber=r.fiber, calories=r.calories, items=r["items"],
                       base=base, slope30=base - win(g, t - pd.Timedelta(minutes=46), t - pd.Timedelta(minutes=29)).mean(),
                       mean3h=h3.mean() if len(h3) >= 12 else np.nan, sd3h=h3.std() if len(h3) >= 12 else np.nan,
                       hour_sin=np.sin(2 * np.pi * (t.hour + t.minute / 60) / 24), hour_cos=np.cos(2 * np.pi * (t.hour + t.minute / 60) / 24),
                       since_meal=min(600.0, (t - earlier.max()).total_seconds() / 60) if len(earlier) else 600.0,
                       a1c=float(b.HbA1c), male=float(str(b.Gender).upper() == "MALE"),
                       rise=post.mean() - base, peak=post.max() - base, t_peak=(post.idxmax() - t).total_seconds() / 60)
            if hr is not None:
                a, c = win(hr, t - pd.Timedelta(minutes=30), t), win(hr, t, t + pd.Timedelta(minutes=120))
                row["hr_pre"] = a.mean() if len(a) >= 15 else np.nan
                row["hr_post"] = c.mean() if len(c) >= 60 else np.nan
            rows.append(row)
    d = pd.DataFrame(rows)
    if "hr_pre" not in d:
        d["hr_pre"], d["hr_post"] = np.nan, np.nan
    return d


def components(values, groups):
    """Between-person share of variance from a one-way layout with unequal group sizes."""
    df = pd.DataFrame({"y": values, "g": groups}).dropna()
    n = df.groupby("g").y.size()
    df = df[df.g.isin(n[n >= 2].index)]
    n = df.groupby("g").y.size()
    k, N = len(n), len(df)
    if k < 3:
        return np.nan, 0, 0
    means = df.groupby("g").y.mean()
    msw = ((df.y - df.g.map(means)) ** 2).sum() / (N - k)
    msb = (n * (means - df.y.mean()) ** 2).sum() / (k - 1)
    n0 = (N - (n ** 2).sum() / N) / (k - 1)
    sb = max(0.0, (msb - msw) / n0)
    return float(sb / (sb + msw)), int(k), int(N)


def share(d, col, rng):
    v, k, N = components(d[col].values, d.pid.values)
    people = d.pid.unique()
    boots = []
    for _ in range(N_BOOT):
        pick = rng.choice(people, len(people))
        b = pd.concat([d[d.pid == p].assign(pid=i) for i, p in enumerate(pick)])
        boots.append(components(b[col].values, b.pid.values)[0])
    return {"between_person_share": round(v, 3), "interval": [round(float(np.nanpercentile(boots, 2.5)), 3), round(float(np.nanpercentile(boots, 97.5)), 3)],
            "people": k, "meals": N}


def main(root, out_path):
    rng = np.random.default_rng(7)
    d = load(root)
    std = d[d.standard]
    per = std.groupby("pid").size()
    res = {"counts": {"people": int(d.pid.nunique()), "usable_meals": int(len(d)), "usable_standard_breakfasts": int(len(std)),
                      "people_with_two_or_more_standard_breakfasts": int((per >= 2).sum()),
                      "standard_breakfasts_per_person_median": float(per.median()) if len(per) else 0,
                      "meals_with_heart_rate_before": int(d.hr_pre.notna().sum())},
           "standard_breakfast": {"carbs_median": round(float(std.carbs.median()), 1),
                                  "carbs_quartiles": [round(float(std.carbs.quantile(.25)), 1), round(float(std.carbs.quantile(.75)), 1)],
                                  "rise_mean_sd": [round(float(std.rise.mean()), 1), round(float(std.rise.std()), 1)],
                                  "peak_mean_sd": [round(float(std.peak.mean()), 1), round(float(std.peak.std()), 1)]}}
    res["primary"] = share(std, "rise", rng)
    res["secondary"] = {"standard breakfast, peak": share(std, "peak", rng),
                        "standard breakfast, baseline before the meal": share(std, "base", rng),
                        "all breakfasts, rise": share(d[d.breakfast], "rise", rng),
                        "all meals, rise": share(d, "rise", rng)}
    # is the person's part explained by glucose before the meal or by HbA1c?
    m = std.groupby("pid").agg(rise=("rise", "mean"), base=("base", "mean"), a1c=("a1c", "first"), n=("rise", "size"))
    m = m[m.n >= 2]
    res["what_goes_with_a_persons_mean_rise"] = {
        "people": int(len(m)), "corr_with_mean_baseline": round(float(m.rise.corr(m.base, method="spearman")), 3),
        "corr_with_hba1c": round(float(m.rise.corr(m.a1c, method="spearman")), 3)}
    # the same meal on different days, within a person: does the state before it matter?
    w = std[std.pid.isin(per[per >= 3].index)].copy()
    for c in ("rise", "base", "slope30", "hr_pre"):
        w[c + "_w"] = w[c] - w.groupby("pid")[c].transform("mean")
    res["within_person_across_days"] = {
        "meals": int(len(w)),
        "corr_rise_with_baseline": round(float(w.rise_w.corr(w.base_w)), 3),
        "corr_rise_with_trend_before": round(float(w.rise_w.corr(w.slope30_w)), 3),
        "corr_rise_with_heart_rate_before": round(float(w.rise_w.corr(w.hr_pre_w)), 3) if w.hr_pre_w.notna().sum() >= 20 else None,
        "meals_with_heart_rate": int(w.hr_pre_w.notna().sum())}
    # sensitivity, added after the planned analysis: 11 standard breakfasts were dropped because another food-log
    # line with 15 g of carbohydrate or more started within two hours. Lines within 30 minutes are merged here.
    d2 = load(root, merge_minutes=30)
    s2 = d2[d2.standard]
    res["sensitivity_lines_within_30_minutes_merged"] = {
        "usable_standard_breakfasts": int(len(s2)), "rise": share(s2, "rise", rng), "peak": share(s2, "peak", rng),
        "all meals, rise": share(d2, "rise", rng)}
    json.dump(res, open(out_path, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
