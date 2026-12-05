"""Experiment 4: does the easy part of a load reveal fitness in real people?

Spec: research/specs/EXPERIMENTS_ROUND1.md (written before the data was opened).
Data: Treadmill maximal exercise tests, University of Malaga (PhysioNet 1.0.1). Not in this repository.

python3 -I exp4_treadmill.py /path/to/dataset-folder results.json

Only aggregate numbers are written out.
"""
import glob
import json
import sys
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import RidgeCV
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
HR_NOISE, RR_NOISE = 2.0, 1.0       # per reading, to stand in for a wrist sensor
EASY = 180                          # seconds after the speed starts to rise
N_BOOT = 2000
Q = ["Age", "Sex", "Height", "Weight"]
HEART = ["hr_end", "hr_rise_per_kmh", "hr_t_half"]
BREATH = ["rr_end", "rr_rise_per_kmh"]
LOADDESC = ["warm_speed", "end_speed", "warm_seconds"]


def window(t, sp):
    """Warm-up plateau and the moment the speed starts to rise, from the speed trace alone."""
    early = (t <= 240) & (sp > 0.5)
    if early.sum() < 5:
        return None
    vals, counts = np.unique(np.round(sp[early], 1), return_counts=True)
    plateau = float(vals[np.argmax(counts)])
    on = np.where(np.abs(sp - plateau) <= 0.15)[0]
    if not len(on):
        return None
    start = on[0]
    up = np.where((sp > plateau + 0.25) & (np.arange(len(sp)) > start))[0]
    if not len(up):
        return None
    t0 = float(t[up[0]])
    if t0 - t[start] < 30 or t.max() < t0 + EASY:
        return None
    return plateau, float(t[start]), t0


def features(df, rng):
    t = df.time.values.astype(float)
    sp = df.Speed.values.astype(float)
    w = window(t, sp)
    if w is None:
        return None
    plateau, t_start, t0 = w
    hr = df.HR.values.astype(float) + rng.normal(0, HR_NOISE, len(df))
    rr = df.RR.values.astype(float) + rng.normal(0, RR_NOISE, len(df))
    warm = (t >= t0 - 30) & (t < t0)
    end = (t >= t0 + EASY - 30) & (t <= t0 + EASY)
    if np.isfinite(hr[warm]).sum() < 5 or np.isfinite(hr[end]).sum() < 5:
        return None
    hw, he = np.nanmean(hr[warm]), np.nanmean(hr[end])
    rw, re = np.nanmean(rr[warm]), np.nanmean(rr[end])
    end_speed = float(np.median(sp[end]))
    dv = end_speed - plateau
    # time to half of the rise, on a 10-second running mean
    seg = (t >= t0) & (t <= t0 + EASY)
    sm = pd.Series(hr[seg]).rolling(5, min_periods=1).mean().values
    half = np.nan
    if he - hw >= 3:
        hit = np.where(sm >= hw + 0.5 * (he - hw))[0]
        half = float(t[seg][hit[0]] - t0) if len(hit) else float(EASY)
    # peak oxygen use: highest 30-second average, per kilogram (lab measurement, no noise added)
    vo2 = pd.Series(df.VO2.values.astype(float), index=pd.to_timedelta(t, unit="s"))
    peak = vo2.rolling("30s", min_periods=5).mean().max()
    return {"warm_speed": plateau, "end_speed": end_speed, "warm_seconds": t0 - t_start,
            "hr_warm": hw, "hr_end": he, "hr_rise_per_kmh": (he - hw) / dv if dv >= 0.5 else np.nan, "hr_t_half": half,
            "rr_warm": rw, "rr_end": re, "rr_rise_per_kmh": (re - rw) / dv if dv >= 0.5 else np.nan,
            "ve_end": float(np.nanmean(df.VE.values.astype(float)[end])), "vo2_peak_abs": float(peak)}


def load(folder, seed=0):
    rng = np.random.default_rng(seed)
    m = pd.read_csv(glob.glob(folder + "/test_measure.csv")[0])
    s = pd.read_csv(glob.glob(folder + "/subject-info.csv")[0])
    rows = []
    for tid, df in m.groupby("ID_test", sort=True):
        f = features(df.sort_values("time"), rng)
        if f is not None:
            f["ID_test"] = tid
            rows.append(f)
    d = pd.DataFrame(rows).merge(s, on="ID_test")
    d["vo2_peak"] = d.vo2_peak_abs / d.Weight
    d["test_no"] = d.ID_test.str.split("_").str[1].astype(int)
    d = d[np.isfinite(d.vo2_peak) & (d.vo2_peak > 10) & (d.vo2_peak < 95)]
    return d, {"tests_in_file": int(s.ID_test.nunique()), "tests_with_easy_window": int(len(d)),
               "people_with_easy_window": int(d.ID.nunique())}


def oof(d, cols, target, groups, model="ridge", seed=0):
    X = d[cols].values.astype(float)
    y = d[target].values.astype(float)
    pred, base = np.zeros(len(d)), np.zeros(len(d))
    for a, b in GroupKFold(10).split(X, y, groups):
        med = np.nanmedian(X[a], axis=0)
        Xa, Xb = np.where(np.isnan(X[a]), med, X[a]), np.where(np.isnan(X[b]), med, X[b])
        if model == "ridge":
            est = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 3, 12)))
        else:
            est = HistGradientBoostingRegressor(max_iter=200, learning_rate=0.05, max_depth=3, random_state=seed)
        pred[b] = est.fit(Xa, y[a]).predict(Xb)
        base[b] = y[a].mean()
    return (y - pred) ** 2, (y - base) ** 2


def skill(e, b):
    return float(1 - e.sum() / b.sum())


def compare(d, sets, target, rng, model="ridge"):
    g = d.ID.values
    err = {k: oof(d, cols, target, g, model) for k, cols in sets.items()}
    out = {k: round(skill(*v), 3) for k, v in err.items()}
    idx = rng.integers(0, len(d), (N_BOOT, len(d)))
    def boot(a, b):
        ea, ba = err[a]
        eb, bb = err[b]
        diff = (1 - ea[idx].sum(1) / ba[idx].sum(1)) - (1 - eb[idx].sum(1) / bb[idx].sum(1))
        return [round(float(np.percentile(diff, 2.5)), 3), round(float(np.percentile(diff, 97.5)), 3)]
    return out, boot


def icc(a, b):
    """One-way intraclass correlation for two measurements per person."""
    x = np.column_stack([a, b])
    n = len(x)
    grand = x.mean()
    msb = 2 * ((x.mean(1) - grand) ** 2).sum() / (n - 1)
    msw = ((x - x.mean(1, keepdims=True)) ** 2).sum() / n
    return float((msb - msw) / (msb + msw))


def boot_ci(fn, n, rng, reps=N_BOOT):
    vals = [fn(rng.integers(0, n, n)) for _ in range(reps)]
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)]


def spearman(a, b):
    return float(pd.Series(a).corr(pd.Series(b), method="spearman"))


def main(folder, out_path):
    rng = np.random.default_rng(1)
    d, counts = load(folder)
    adults = d[d.Age >= 18]
    first = adults.sort_values("test_no").groupby("ID", as_index=False).first()
    res = {"counts": {**counts, "adults_first_test": int(len(first)),
                      "standard_protocol_share": round(float(((first.warm_speed.round() == 5) & (first.end_speed.round() == 8)).mean()), 3)},
           "describe": {"peak_oxygen_use_ml_kg_min": [round(float(first.vo2_peak.mean()), 1), round(float(first.vo2_peak.std()), 1)],
                        "age": [round(float(first.Age.mean()), 1), round(float(first.Age.std()), 1)],
                        "share_male": round(float(1 - first.Sex.mean()), 2),   # Sex is coded 0 male, 1 female
                        "hr_end": [round(float(first.hr_end.mean()), 1), round(float(first.hr_end.std()), 1)],
                        "hr_warm": [round(float(first.hr_warm.mean()), 1), round(float(first.hr_warm.std()), 1)]}}

    sets = {"1 questionnaire": Q, "2 questionnaire + warm-up heart rate": Q + ["hr_warm"],
            "3 questionnaire + easy-part heart response": Q + HEART,
            "4 easy-part heart response alone": HEART,
            "5 model 3 + easy-part breathing response": Q + HEART + BREATH,
            "control: questionnaire + load description": Q + LOADDESC,
            "control: model 3 + load description": Q + HEART + LOADDESC}
    sk, boot = compare(first, sets, "vo2_peak", rng)
    res["primary"] = {"skill": sk,
                      "gain_model3_over_model1": round(sk["3 questionnaire + easy-part heart response"] - sk["1 questionnaire"], 3),
                      "gain_interval": boot("3 questionnaire + easy-part heart response", "1 questionnaire"),
                      "gain_model3_over_model2": round(sk["3 questionnaire + easy-part heart response"] - sk["2 questionnaire + warm-up heart rate"], 3),
                      "gain_3_over_2_interval": boot("3 questionnaire + easy-part heart response", "2 questionnaire + warm-up heart rate"),
                      "gain_with_load_description_on_both_sides":
                          round(sk["control: model 3 + load description"] - sk["control: questionnaire + load description"], 3),
                      "gain_with_load_description_interval": boot("control: model 3 + load description", "control: questionnaire + load description"),
                      "model4_minus_model1": round(sk["4 easy-part heart response alone"] - sk["1 questionnaire"], 3),
                      "gain_from_breathing": round(sk["5 model 3 + easy-part breathing response"] - sk["3 questionnaire + easy-part heart response"], 3),
                      "gain_from_breathing_interval": boot("5 model 3 + easy-part breathing response", "3 questionnaire + easy-part heart response")}
    # sensitivity: free-form model, standard protocol only, all ages
    sk2, boot2 = compare(first, {"1": Q, "3": Q + HEART}, "vo2_peak", rng, model="trees")
    std = first[(first.warm_speed.round() == 5) & (first.end_speed.round() == 8)]
    sk3, boot3 = compare(std, {"1": Q, "3": Q + HEART}, "vo2_peak", rng)
    allages = d.sort_values("test_no").groupby("ID", as_index=False).first()
    sk4, boot4 = compare(allages, {"1": Q, "3": Q + HEART}, "vo2_peak", rng)
    res["sensitivity"] = {"boosted trees": {"skill_1": sk2["1"], "skill_3": sk2["3"], "gain_interval": boot2("3", "1")},
                          "standard protocol only": {"people": int(len(std)), "skill_1": sk3["1"], "skill_3": sk3["3"], "gain_interval": boot3("3", "1")},
                          "all ages": {"people": int(len(allages)), "skill_1": sk4["1"], "skill_3": sk4["3"], "gain_interval": boot4("3", "1")}}

    # stability and change between a person's first and second test
    two = adults.sort_values("test_no").groupby("ID").filter(lambda x: len(x) >= 2)
    a = two.sort_values("test_no").groupby("ID").nth(0).set_index("ID")
    b = two.sort_values("test_no").groupby("ID").nth(1).set_index("ID").loc[a.index]
    same = ((a.warm_speed.round() == b.warm_speed.round()) & (a.end_speed.round() == b.end_speed.round())).values
    stab = {"people_with_two_tests": int(len(a)), "same_protocol_pairs": int(same.sum())}
    for name, mask in (("all pairs", np.ones(len(a), bool)), ("same protocol", same)):
        A, B = a[mask], b[mask]
        row = {}
        for col in ["hr_end", "hr_rise_per_kmh", "hr_t_half", "hr_warm", "vo2_peak", "ve_end"]:
            ok = np.isfinite(A[col].values) & np.isfinite(B[col].values)
            x, y = A[col].values[ok], B[col].values[ok]
            row[col] = {"n": int(ok.sum()), "icc": round(icc(x, y), 3),
                        "interval": boot_ci(lambda i: icc(x[i], y[i]), len(x), rng)}
        ok = np.isfinite(A.hr_end.values) & np.isfinite(B.hr_end.values)
        xe, ye, xw, yw = A.hr_end.values[ok], B.hr_end.values[ok], A.hr_warm.values[ok], B.hr_warm.values[ok]
        row["hr_end_minus_hr_warm"] = {"difference": round(icc(xe, ye) - icc(xw, yw), 3),
                                       "interval": boot_ci(lambda i: icc(xe[i], ye[i]) - icc(xw[i], yw[i]), len(xe), rng)}
        dh, dv = (B.hr_end - A.hr_end).values[ok], (B.vo2_peak - A.vo2_peak).values[ok]
        dw = (B.hr_warm - A.hr_warm).values[ok]
        dkg = (B.Weight - A.Weight).values[ok]
        row["change"] = {"n": int(ok.sum()),
                         "corr_change_hr_end_with_change_peak_oxygen": round(spearman(dh, dv), 3),
                         "interval": boot_ci(lambda i: spearman(dh[i], dv[i]), len(dh), rng),
                         "corr_change_hr_warm_with_change_peak_oxygen": round(spearman(dw, dv), 3),
                         "interval_warm": boot_ci(lambda i: spearman(dw[i], dv[i]), len(dw), rng),
                         "sd_change_peak_oxygen": round(float(np.std(dv)), 2), "sd_change_hr_end": round(float(np.std(dh)), 2),
                         "sd_change_weight_kg": round(float(np.std(dkg)), 2)}
        stab[name] = row
    res["between_tests"] = stab

    # across systems: does the heart's response help estimate the breathing response?
    sets = {"questionnaire": Q, "questionnaire + heart": Q + ["hr_warm"] + HEART,
            "questionnaire + load": Q + LOADDESC, "questionnaire + load + heart": Q + LOADDESC + ["hr_warm"] + HEART}
    sk5, boot5 = compare(first, sets, "ve_end", rng)
    res["across_systems"] = {"target": "ventilation at the end of the easy part", "skill": sk5,
                             "gain_beyond_questionnaire": round(sk5["questionnaire + heart"] - sk5["questionnaire"], 3),
                             "interval": boot5("questionnaire + heart", "questionnaire"),
                             "gain_beyond_questionnaire_and_load": round(sk5["questionnaire + load + heart"] - sk5["questionnaire + load"], 3),
                             "interval_with_load": boot5("questionnaire + load + heart", "questionnaire + load")}
    json.dump(res, open(out_path, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
