"""Exam 1: does knowing the action help predict the body's response? (CGMacros)

Data: CGMacros v1.0.0 on PhysioNet (45 people, 10 days, two glucose sensors,
logged meals with macronutrients, Fitbit). Licence CC BY-NC-SA 4.0: research use
only. The data is NOT in this repository; download it and pass its folder.

Run:  python3 -I exam1_cgmacros.py /path/to/CGMacros [results.json]

Target: mean glucose rise over the 2 hours after a logged meal (mg/dL above the
pre-meal baseline), from the Libre sensor.
"""
import glob
import json
import sys

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ALPHAS = np.logspace(-1, 3, 13)
STATE = ["base", "slope30", "mean3h", "sd3h", "hour_sin", "hour_cos"]          # glucose sensor before the meal
MEAL = ["carbs", "protein", "fat", "fiber", "calories", "is_snack", "since_meal"]  # the logged action
WATCH = ["hr_pre", "act_pre", "hr_post", "act_post"]                          # Fitbit before and after
BASELINE = ["base_c", "mean3h_c", "pbase", "psd"]                               # the person's own running baseline
CLINIC = ["a1c", "fasting_glu", "insulin", "bmi", "age", "male"]                # one clinic visit


def load(root):
    bio = pd.read_csv(root + "/bio.csv")
    bio.columns = [c.strip() for c in bio.columns]
    rows, sensor_rows, peaks = [], [], []
    for path in sorted(glob.glob(root + "/CGMacros-0*/CGMacros-0*.csv")):
        pid = int(path[-7:-4])
        d = pd.read_csv(path)
        d.columns = [c.strip() for c in d.columns]
        d = d.loc[:, ~d.columns.duplicated()]
        if "Calories (Activity)" not in d:                       # one file lacks it; filled later
            d["Calories (Activity)"] = np.nan
        act = d["Calories (Activity)"]                           # the one activity measure all files share
        t = pd.to_datetime(d["Timestamp"])
        d["minute"] = ((t - t.iloc[0]).dt.total_seconds() // 60).astype(int)
        d["hour"] = t.dt.hour + t.dt.minute / 60
        d = d.drop_duplicates("minute").set_index("minute")
        d = d.reindex(range(d.index.min(), d.index.max() + 1))
        g, dex = d["Libre GL"], d["Dexcom GL"]
        b = bio[bio["subject"] == pid].iloc[0]
        both = pd.concat([g, dex], axis=1).dropna().iloc[::15]      # one paired reading per 15 min
        sensor_rows.append(pd.DataFrame({"pid": pid, "libre": both.iloc[:, 0], "dexcom": both.iloc[:, 1]}))
        meals = d[d["Meal Type"].notna() & d["Carbs"].notna()]
        meal_minutes = meals.index.values
        for m, r in meals.iterrows():
            if r["Carbs"] > 300 or r["Fat"] > 200 or (r["Fiber"] > 100) or r["Calories"] > 2500:
                continue                                           # data-entry outliers
            later = meal_minutes[(meal_minutes > m) & (meal_minutes <= m + 120)]
            if any(d.loc[later, "Carbs"] >= 15):
                continue                                           # another real meal inside the window
            pre, post = g.loc[m - 10:m], g.loc[m + 1:m + 120]
            if pre.notna().sum() < 5 or post.notna().sum() < 100 or g.loc[m - 180:m].notna().sum() < 120:
                continue
            base = pre.mean()
            pbase, psd = g.loc[:m].mean(), g.loc[:m].std()       # this person's glucose so far
            earlier = meal_minutes[meal_minutes < m]
            row = dict(pid=pid, minute=m, base=base, pbase=pbase, psd=psd,
                       base_c=base - pbase, mean3h_c=g.loc[m - 180:m].mean() - pbase,
                       slope30=base - g.loc[m - 40:m - 30].mean(),
                       mean3h=g.loc[m - 180:m].mean(), sd3h=g.loc[m - 180:m].std(),
                       hour_sin=np.sin(2 * np.pi * r["hour"] / 24), hour_cos=np.cos(2 * np.pi * r["hour"] / 24),
                       carbs=r["Carbs"], protein=r["Protein"], fat=r["Fat"], fiber=r["Fiber"], calories=r["Calories"],
                       is_snack=float(str(r["Meal Type"]).lower().startswith("snack")),
                       since_meal=min(600, m - earlier.max()) if len(earlier) else 600,
                       hr_pre=d["HR"].loc[m - 30:m].mean(), act_pre=act.loc[m - 60:m].mean(),
                       hr_post=d["HR"].loc[m + 1:m + 120].mean(), act_post=act.loc[m + 1:m + 120].mean(),
                       a1c=b["A1c PDL (Lab)"], fasting_glu=b["Fasting GLU - PDL (Lab)"], insulin=b["Insulin"],
                       bmi=b["BMI"], age=b["Age"], male=float(b["Gender"] == "M"),
                       rise=post.mean() - base, peak=post.max() - base, t_peak=int(post.idxmax() - m))
            dpre, dpost = dex.loc[m - 10:m], dex.loc[m + 1:m + 120]
            row["rise_dexcom"] = dpost.mean() - dpre.mean() if dpre.notna().sum() >= 2 and dpost.notna().sum() >= 20 else np.nan
            rows.append(row)
    return pd.DataFrame(rows), pd.concat(sensor_rows)


def model():
    return make_pipeline(StandardScaler(), RidgeCV(alphas=ALPHAS))


def fill(train, test, cols):
    med = train[cols].median()
    return train[cols].fillna(med).values, test[cols].fillna(med).values


def new_person(df, cols, target="rise", boosted=False):
    """Leave one person out: train on everyone else, predict a person never seen."""
    pred = pd.Series(index=df.index, dtype=float)
    for pid in df["pid"].unique():
        tr, te = df[df.pid != pid], df[df.pid == pid]
        Xa, Xb = fill(tr, te, cols)
        m = HistGradientBoostingRegressor(max_depth=3, max_iter=200, learning_rate=0.05) if boosted else model()
        pred[te.index] = m.fit(Xa, tr[target]).predict(Xb)
    return pred


def r2(y, p):
    return float(1 - ((y - p) ** 2).sum() / ((y - y.mean()) ** 2).sum())


def within_person_r(df, pred, target="rise"):
    """Average correlation, inside each person, between predicted and actual."""
    return float(np.mean([np.corrcoef(g[target], pred[g.index])[0, 1] for _, g in df.groupby("pid") if len(g) >= 8]))


def personal_exam(df, cols, target="rise"):
    """Each person's first 60% of meals are theirs to learn from; the last 40% are the exam.
    Skill = 1 - error / error of predicting that person's own average rise."""
    shared = new_person(df, cols, target)
    shared_b = new_person(df, cols + BASELINE, target)
    sse = dict(mean=0.0, shared=0.0, shared_offset=0.0, shared_baseline=0.0,
               shared_baseline_calibrated=0.0, personal=0.0)
    n_people = n_meals = 0
    for _, g in df.groupby("pid"):
        g = g.sort_values("minute")
        k = int(len(g) * 0.6)
        if k < 8 or len(g) - k < 4:
            continue
        tr, te = g.iloc[:k], g.iloc[k:]
        y = te[target].values
        n_people += 1; n_meals += len(te)
        sse["mean"] += ((y - tr[target].mean()) ** 2).sum()
        sse["shared"] += ((y - shared[te.index]) ** 2).sum()
        sse["shared_offset"] += ((y - (shared[te.index] + (tr[target] - shared[tr.index]).mean())) ** 2).sum()
        sse["shared_baseline"] += ((y - shared_b[te.index]) ** 2).sum()
        a = np.polyfit(shared_b[tr.index], tr[target], 1)                   # personal slope and offset
        sse["shared_baseline_calibrated"] += ((y - np.polyval(a, shared_b[te.index])) ** 2).sum()
        Xa, Xb = fill(tr, te, cols)
        sse["personal"] += ((y - model().fit(Xa, tr[target]).predict(Xb)) ** 2).sum()
    out = {k: round(1 - v / sse["mean"], 3) for k, v in sse.items() if k != "mean"}
    out["people"], out["exam_meals"] = n_people, n_meals
    return out


def main(root, out=None):
    df, sensors = load(root)
    res = {"meals_used": int(len(df)), "people": int(df.pid.nunique()),
           "rise_mean": round(df.rise.mean(), 1), "rise_sd": round(df.rise.std(), 1)}
    print(f"{res['meals_used']} clean meals from {res['people']} people; "
          f"mean 2-hour rise {res['rise_mean']} mg/dL (sd {res['rise_sd']})")

    print("\nA. Does the action help?  Person never seen before (leave one person out)")
    res["A"] = {}
    for name, cols in (("state only", STATE), ("state + meal", STATE + MEAL)):
        p = new_person(df, cols)
        res["A"][name] = dict(r2=round(r2(df.rise, p), 3), within_person_r=round(within_person_r(df, p), 3))
        print(f"  {name:14s} R2 = {res['A'][name]['r2']:.3f}   within-person r = {res['A'][name]['within_person_r']:.3f}")

    print("\nB. Shared or personal?  Skill on each person's later meals (0 = their own average)")
    res["B"] = {}
    for name, cols in (("state only", STATE), ("state + meal", STATE + MEAL)):
        res["B"][name] = personal_exam(df, cols)
        print(f"  {name:14s} " + "  ".join(f"{k}={v:+.2f}" if isinstance(v, float) else f"{k}={v}" for k, v in res["B"][name].items()))

    print("\nC. What is each data source worth?  New person, R2 / within-person r")
    res["C"] = {}
    sources = (("meal log", MEAL), ("glucose sensor before meal", STATE), ("watch", WATCH), ("one clinic visit", CLINIC))
    combos = [("meal log only", [0]), ("watch only", [2]), ("meal log + watch", [0, 2]),
              ("meal log + clinic visit", [0, 3]), ("meal log + watch + clinic visit", [0, 2, 3]),
              ("meal log + glucose sensor", [0, 1]), ("everything", [0, 1, 2, 3])]
    for name, idx in combos:
        cols = sum((sources[i][1] for i in idx), [])
        p = new_person(df, cols)
        res["C"][name] = dict(r2=round(r2(df.rise, p), 3), within_person_r=round(within_person_r(df, p), 3))
        print(f"  {name:34s} {res['C'][name]['r2']:.3f} / {res['C'][name]['within_person_r']:.3f}")

    print("\nD. Does the response depend on the state before it?  New person, everything")
    allc = STATE + MEAL + WATCH + CLINIC
    lin, gbm = new_person(df, allc), new_person(df, allc, boosted=True)
    res["D"] = dict(additive_r2=round(r2(df.rise, lin), 3), interacting_r2=round(r2(df.rise, gbm), 3))
    print(f"  additive (ridge) R2 = {res['D']['additive_r2']:.3f}   with interactions (boosted trees) R2 = {res['D']['interacting_r2']:.3f}")

    print("\nE. Delay: minutes from meal to glucose peak")
    tp = df.groupby("pid")["t_peak"]
    res["E"] = dict(median=float(df.t_peak.median()), q25=float(df.t_peak.quantile(.25)), q75=float(df.t_peak.quantile(.75)),
                    sd_between_people=round(float(tp.mean().std()), 1), sd_within_person=round(float(tp.std().mean()), 1))
    print("  " + "  ".join(f"{k}={v}" for k, v in res["E"].items()))

    print("\nF. Two glucose sensors on the same person: levels against changes")
    diff = sensors.libre - sensors.dexcom
    bias_by_person = diff.groupby(sensors.pid).mean()
    resid = diff - sensors.pid.map(bias_by_person)
    both = df.dropna(subset=["rise_dexcom"])
    res["F"] = dict(paired_readings=int(len(sensors)), mean_bias=round(float(diff.mean()), 1),
                    sd_of_difference=round(float(diff.std()), 1),
                    sd_of_personal_bias=round(float(bias_by_person.std()), 1),
                    sd_after_removing_personal_bias=round(float(resid.std()), 1),
                    level_mean_abs_diff=round(float(diff.abs().mean()), 1),
                    level_mean_abs_diff_after_personal_bias=round(float(resid.abs().mean()), 1),
                    level_correlation=round(float(np.corrcoef(sensors.libre, sensors.dexcom)[0, 1]), 3),
                    meal_rise_correlation=round(float(np.corrcoef(both.rise, both.rise_dexcom)[0, 1]), 3),
                    meal_rise_mean_abs_diff=round(float((both.rise - both.rise_dexcom).abs().mean()), 1))
    print("  " + "  ".join(f"{k}={v}" for k, v in res["F"].items()))
    if out:
        json.dump(res, open(out, "w"), indent=2)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
