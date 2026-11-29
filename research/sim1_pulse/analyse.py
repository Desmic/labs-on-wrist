"""What do two standard exercise loads reveal about a virtual person?

Reads the per-volunteer files written by volunteers.py and asks four questions.

  A. Hidden body: can quantities a wearable cannot measure (lean mass, blood volume, stroke volume...)
     be estimated from resting vitals, and do responses to a load add anything?
  B. Event forecast: does a person's response to the easy load predict their response to the hard one?
  C. Across systems: does the heart's response predict the breathing and temperature responses?
  D. Axes: how many independent ways do people differ at rest, and with responses included?

Everything is leave-one-volunteer-out. "Skill" is the share of squared error removed compared with
guessing the average of the other volunteers. Sensor noise is added at wearable-like levels.

Usage:  python3 -I analyse.py /path/to/volunteer_dir results.json
"""
import glob
import json
import sys
import warnings

import numpy as np
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
NOISE = {"HeartRate": 2.0, "RespirationRate": 1.0, "OxygenSaturation": 0.01, "SkinTemperature": 0.1,
         "SystolicArterialPressure": 5.0, "DiastolicArterialPressure": 4.0}       # SD per reading
WEAR = list(NOISE)
N_NOISE = 30


def load(folder):
    people = []
    for path in sorted(glob.glob(folder + "/v*.json")):
        d = json.load(open(path))
        cols = d["columns"]
        phase = np.array([r[1] for r in d["rows"]])
        X = np.array([[np.nan if x is None else x for x in r[2:]] for r in d["rows"]], float)
        people.append({"spec": d["spec"], "body": {k: v["value"] for k, v in d["body"].items()},
                       "phase": phase, "ts": {c: X[:, i] for i, c in enumerate(cols[2:])}})
    return people


def features(p, rng=None):
    """Summaries a wearable plus a cuff could produce. With rng, wearable-level noise is added first."""
    ts = {c: p["ts"][c].copy() for c in WEAR}
    if rng is not None:
        for c in WEAR:
            ts[c] = ts[c] + rng.normal(0, NOISE[c], len(ts[c]))
    ph = p["phase"]
    rest = {c: ts[c][ph == "rest"].mean() for c in WEAR}
    for c in ("SystolicArterialPressure", "DiastolicArterialPressure"):
        rest[c] = ts[c][ph == "rest"][:2].mean()                 # two cuff readings, not a continuous trace
    f = {"rest_" + c: rest[c] for c in WEAR}
    for load_, rec in (("easy", "recover1"), ("hard", "recover2")):
        on, off = ts["HeartRate"][ph == load_], ts["HeartRate"][ph == rec]
        end = on[-12:].mean()                                    # last minute of the load
        f[f"{load_}_hr_rise"] = end - rest["HeartRate"]
        f[f"{load_}_hr_drop_1min"] = end - off[10:14].mean()      # about one minute after stopping
        half = rest["HeartRate"] + 0.5 * (end - rest["HeartRate"])
        smooth = np.convolve(off, np.ones(5) / 5, mode="same")
        below = np.where(smooth[2:-2] <= half)[0]
        f[f"{load_}_hr_half_recovery_s"] = float((below[0] + 2) * 5 if len(below) else 5 * len(off))
        up = np.convolve(on, np.ones(5) / 5, mode="same")
        above = np.where(up[2:-2] >= half)[0]
        f[f"{load_}_hr_half_rise_s"] = float((above[0] + 2) * 5 if len(above) else 5 * len(on))
        f[f"{load_}_rr_rise"] = ts["RespirationRate"][ph == load_][-12:].mean() - rest["RespirationRate"]
        f[f"{load_}_spo2_fall"] = rest["OxygenSaturation"] - ts["OxygenSaturation"][ph == load_][-12:].mean()
        f[f"{load_}_skin_change"] = ts["SkinTemperature"][ph == rec][-12:].mean() - rest["SkinTemperature"]
        # one cuff reading right after the load (noise of a single reading, not an average)
        for c, k in (("SystolicArterialPressure", "sys"), ("DiastolicArterialPressure", "dia")):
            f[f"{load_}_{k}_change"] = ts[c][ph == load_][-1] - rest[c]
    return f


def loo(X, y):
    """Leave-one-out skill of a ridge model. X [n, p], y [n]."""
    n = len(y)
    pred, base = np.zeros(n), np.zeros(n)
    for i in range(n):
        tr = np.arange(n) != i
        base[i] = y[tr].mean()
        if X.shape[1] == 0:
            pred[i] = base[i]
            continue
        m = make_pipeline(StandardScaler(), RidgeCV(alphas=np.logspace(-2, 3, 11))).fit(X[tr], y[tr])
        pred[i] = m.predict(X[i:i + 1])[0]
    return float(1 - ((y - pred) ** 2).sum() / ((y - base) ** 2).sum())


def n_axes(X, rng, n_perm=300):
    X = (X - X.mean(0)) / X.std(0)
    ev = np.sort(np.linalg.eigvalsh(np.corrcoef(X.T)))[::-1]
    null = np.array([np.sort(np.linalg.eigvalsh(np.corrcoef(
        np.column_stack([rng.permutation(X[:, j]) for j in range(X.shape[1])]).T)))[::-1] for _ in range(n_perm)])
    thr = np.percentile(null, 95, axis=0)
    k = 0
    while k < len(ev) and ev[k] > thr[k]:
        k += 1
    return k


def main(folder, out_path):
    rng = np.random.default_rng(5)
    people = load(folder)
    n = len(people)
    demo = np.array([[p["spec"]["male"], p["spec"]["age_yr"], p["spec"]["height_cm"], p["spec"]["weight_kg"]]
                     for p in people], float)
    clean = [features(p) for p in people]
    noisy = [[features(p, rng) for p in people] for _ in range(N_NOISE)]
    names = list(clean[0])
    REST = [k for k in names if k.startswith("rest_")]
    EASY = [k for k in names if k.startswith("easy_")]
    HARD = [k for k in names if k.startswith("hard_")]
    HEART = lambda L: [f"{L}_hr_rise", f"{L}_hr_drop_1min", f"{L}_hr_half_recovery_s", f"{L}_hr_half_rise_s"]
    mat = lambda F, cols: np.array([[f[c] for c in cols] for f in F], float)

    def skill(sets, y_of, with_demo):
        """Average over noise draws. Inputs are noisy; the thing being predicted is not."""
        out = []
        for F in noisy:
            X = mat(F, sets)
            if with_demo:
                X = np.column_stack([demo, X])
            out.append(loo(X, y_of))
        return round(float(np.mean(out)), 3)

    res = {"volunteers": n, "noise_sd_per_reading": NOISE}

    # how the volunteers responded
    hr_max = np.array([p["body"]["heart_rate_maximum"] for p in people])
    peak = np.array([p["ts"]["HeartRate"][p["phase"] == "hard"].max() for p in people])
    desc = {}
    for k in ("rest_HeartRate", "easy_hr_rise", "hard_hr_rise", "easy_hr_half_recovery_s", "hard_hr_half_recovery_s",
              "easy_rr_rise", "hard_rr_rise", "hard_spo2_fall"):
        v = mat(clean, [k])[:, 0]
        desc[k] = {"mean": round(float(v.mean()), 2), "sd": round(float(v.std()), 2),
                   "min": round(float(v.min()), 2), "max": round(float(v.max()), 2)}
    desc["share_at_heart_rate_ceiling_in_hard_load"] = round(float((peak >= hr_max - 1).mean()), 2)
    res["responses"] = desc

    # A. hidden body
    hidden = {"lean_body_mass_kg": [p["body"]["lean_body_mass"] for p in people],
              "body_fat_fraction": [p["spec"]["fat_fraction"] for p in people],
              "blood_volume_mL": [p["body"]["blood_volume_baseline"] for p in people],
              "basal_metabolic_rate": [p["body"]["basal_metabolic_rate"] for p in people],
              "total_lung_capacity_L": [p["body"]["total_lung_capacity"] for p in people],
              "resting_stroke_volume_mL": [p["ts"]["HeartStrokeVolume"][p["phase"] == "rest"].mean() for p in people],
              "resting_cardiac_output": [p["ts"]["CardiacOutput"][p["phase"] == "rest"].mean() for p in people],
              "resting_oxygen_use": [p["ts"]["OxygenConsumptionRate"][p["phase"] == "rest"].mean() for p in people],
              "age_yr": [p["spec"]["age_yr"] for p in people],
              "weight_kg": [p["spec"]["weight_kg"] for p in people]}
    res["A_hidden_body"] = {}
    for name, y in hidden.items():
        y = np.array(y, float)
        res["A_hidden_body"][name] = {
            "rest_only": skill(REST, y, False),
            "rest_plus_easy_load": skill(REST + EASY, y, False),
            "rest_plus_both_loads": skill(REST + EASY + HARD, y, False),
            "questionnaire_only": None if name in ("age_yr", "weight_kg") else round(loo(demo, y), 3),
            "questionnaire_rest_both_loads": None if name in ("age_yr", "weight_kg")
            else skill(REST + EASY + HARD, y, True)}

    # B. event forecast: the hard-load response from the easy-load response
    res["B_event_forecast"] = {}
    for target in HARD:
        y = mat(clean, [target])[:, 0]
        res["B_event_forecast"][target] = {
            "questionnaire_and_rest": skill(REST, y, True),
            "plus_easy_load_response": skill(REST + EASY, y, True),
            "easy_load_response_alone": skill(EASY, y, False)}

    # C. across systems: heart response -> breathing, oxygen and skin responses to the same load
    res["C_across_systems"] = {}
    for target in ("hard_rr_rise", "hard_spo2_fall", "hard_skin_change", "easy_rr_rise", "easy_spo2_fall"):
        L = target.split("_")[0]
        y = mat(clean, [target])[:, 0]
        res["C_across_systems"][target] = {"questionnaire_and_rest": skill(REST, y, True),
                                           "plus_heart_response": skill(REST + HEART(L), y, True)}
    # and the other direction: breathing response -> heart response
    for target in ("hard_hr_rise", "hard_hr_half_recovery_s"):
        y = mat(clean, [target])[:, 0]
        res["C_across_systems"][target] = {
            "questionnaire_and_rest": skill(REST, y, True),
            "plus_breathing_response": skill(REST + ["hard_rr_rise", "hard_spo2_fall"], y, True)}

    # the same question when nothing is known about the person except what the sensors show:
    # here body size is a hidden trait that both systems share
    res["C_across_systems_no_questionnaire"] = {}
    for target in ("hard_rr_rise", "hard_spo2_fall", "hard_skin_change"):
        y = mat(clean, [target])[:, 0]
        res["C_across_systems_no_questionnaire"][target] = {"rest_only": skill(REST, y, False),
                                                            "plus_heart_response": skill(REST + HEART("hard"), y, False)}
    for target in ("hard_hr_rise",):
        y = mat(clean, [target])[:, 0]
        res["C_across_systems_no_questionnaire"][target] = {
            "rest_only": skill(REST, y, False),
            "plus_breathing_response": skill(REST + ["hard_rr_rise", "hard_spo2_fall"], y, False)}

    # D. axes of difference between people (noise-free, so this is the simulator's own structure)
    res["D_axes"] = {"rest_features": len(REST), "axes_at_rest": n_axes(mat(clean, REST), rng),
                     "all_features": len(names), "axes_with_responses": n_axes(mat(clean, names), rng),
                     "axes_questionnaire_plus_rest": n_axes(np.column_stack([demo, mat(clean, REST)]), rng),
                     "axes_questionnaire_rest_responses": n_axes(np.column_stack([demo, mat(clean, names)]), rng)}
    json.dump(res, open(out_path, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
