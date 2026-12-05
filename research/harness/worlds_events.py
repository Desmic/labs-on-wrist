"""Event worlds for the growth harness v1.

Known-answer worlds: invented people responding to loads, with chosen mechanisms planted.
Real world: CGMacros meals (glucose and heart responses to logged meals).
Mechanistic world: Pulse virtual volunteers doing eight exercise loads each.
"""
import glob
import json
import os
import sys

import numpy as np

ALL = ["load", "load curve", "context", "state-dependent response", "traits", "traits change response",
       "carry-over", "coupling", "personal level", "personal gain", "noise by person", "noise by load",
       "noise by traits", "heavy tails", "free-form remainder"]


def never(*allowed):
    return [f for f in ALL if f not in allowed]


# name -> (knobs, families that must be found, families that must not be found)
KNOWN = {
    "E0 noise only": (dict(), [], never()),
    "E1 dose only": (dict(dose=True), ["load"], never("load")),
    "E2 curve, context, state-dependent, noise grows with load":
        (dict(dose=True, curve=True, context=True, state_dep=True, hetero=True),
         ["load", "load curve", "context", "state-dependent response", "noise by load"],
         never("load", "load curve", "context", "state-dependent response", "noise by load")),
    "E3 separate personal levels, noisy people":
        (dict(dose=True, offset="separate", noisy_people=True),
         ["load", "personal level", "noise by person"],
         never("load", "personal level", "noise by person", "carry-over")),
    "E4 one shared personal trait, personal gain":
        (dict(dose=True, offset="shared", personal_gain=True),
         ["load", "personal level", "personal gain"],
         never("load", "personal level", "personal gain", "carry-over", "coupling")),
    "E5 carry-over, traits change response":
        (dict(dose=True, carry=True, traits_x_load=True),
         ["load", "carry-over", "traits change response"],
         never("load", "carry-over", "traits change response", "personal gain", "personal level")),
    # round 3
    "E6 dose, heavy-tailed noise":
        (dict(dose=True, heavy=True), ["load", "heavy tails"], never("load", "heavy tails")),
    # a questionnaire trait sets the level. The trait piece and the personal level piece can both express it,
    # so neither is required by name; run_events.py reports whether at least one was grown.
    "E7 a questionnaire trait sets the level":
        (dict(dose=True, trait_level=True), ["load"], never("load", "traits", "personal level")),
}


def make(knobs, seed, P=60, E=40, R=4, noise=0.7):
    rng = np.random.default_rng(seed)
    n = P * E
    person = np.repeat(np.arange(P), E)
    order = np.tile(np.arange(E), P)
    dose = rng.uniform(0, 2, n)
    kind = rng.normal(size=n)                          # a second descriptor of the load, with no effect
    c1, c2 = rng.normal(size=n), rng.normal(size=n)    # state before the event; c2 has no effect
    q = rng.normal(size=(P, 2))                        # two questionnaire traits per person
    b = rng.uniform(0.5, 1.0, R) * rng.choice([-1, 1], R)
    Y = np.zeros((n, R))
    if knobs.get("dose"):
        g = 1.0
        if knobs.get("personal_gain"):
            g = (1 + 0.6 * rng.normal(size=P))[person]
        if knobs.get("traits_x_load"):
            g = g + 0.5 * q[person, 0]
        Y += (np.asarray(g) * (dose - 1))[:, None] * b
    if knobs.get("curve"):
        Y += -0.8 * ((dose - 1) ** 2 - 1 / 3)[:, None] * np.abs(b)
    if knobs.get("context"):
        Y += 0.5 * c1[:, None] * rng.uniform(0.6, 1.0, R)
    if knobs.get("state_dep"):
        Y += 0.5 * (c1 * (dose - 1))[:, None] * b
    if knobs.get("trait_level"):
        Y += 0.6 * q[person, 0][:, None] * (rng.uniform(0.6, 1.0, R) * rng.choice([-1, 1], R))
    if knobs.get("offset") == "separate":
        Y += rng.normal(0, 0.8, (P, R))[person]
    if knobs.get("offset") == "shared":
        Y += rng.normal(size=P)[person][:, None] * (rng.uniform(0.6, 1.0, R) * rng.choice([-1, 1], R))
    sd = np.full(n, noise)
    if knobs.get("hetero"):
        sd = sd * (0.4 + 0.6 * dose)
    if knobs.get("noisy_people"):
        sd = sd * np.exp(rng.normal(0, 0.45, P))[person]
    eps = rng.normal(size=(n, R)) * sd[:, None]
    if knobs.get("heavy"):                             # same spread, fatter tails (Student t, 3 degrees of freedom)
        eps = rng.standard_t(3, size=(n, R)) / np.sqrt(3.0) * sd[:, None]
    if knobs.get("carry"):                             # part of each response is a rebound from the last one
        Y = Y + eps
        for i in range(n):
            if order[i] > 0:
                Y[i] -= 0.45 * Y[i - 1]
    else:
        Y = Y + eps
    Y[rng.random(Y.shape) < 0.05] = np.nan
    return {"person": person, "order": order, "Y": Y, "channels": [f"r{k}" for k in range(R)],
            "blocks": {"load": np.column_stack([dose, kind]), "context": np.column_stack([c1, c2]), "traits": q[person]}}


def cgmacros(root):
    """Meals as events. Four response channels: three from the glucose sensor, one from the heart."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "exam1_cgmacros"))
    from exam1_cgmacros import load
    d, _ = load(root)
    d = d.sort_values(["pid", "minute"]).reset_index(drop=True)
    d["heart_change"] = d["hr_post"] - d["hr_pre"]
    load_cols = ["carbs", "protein", "fat", "fiber", "calories", "is_snack"]
    context = ["base", "slope30", "mean3h", "sd3h", "hour_sin", "hour_cos", "since_meal", "hr_pre", "act_pre"]
    traits = ["a1c", "fasting_glu", "insulin", "bmi", "age", "male"]
    return {"person": d["pid"].to_numpy(), "order": d["minute"].to_numpy(),
            "Y": d[["rise", "peak", "t_peak", "heart_change"]].to_numpy(float),
            "channels": ["glucose rise (2 h mean)", "glucose peak", "time to peak", "heart rate change"],
            "blocks": {"load": d[load_cols].to_numpy(float), "context": d[context].to_numpy(float),
                       "traits": d[traits].to_numpy(float)}}


def bigideas(root, wrist=True):
    """The second meal world: 16 adults, Dexcom G6 and a wristband. Same channels and blocks as cgmacros,
    with what this dataset has: two questionnaire traits, and no activity measure before the meal."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "exp7_meals2"))
    from exp7_meals2 import load
    d = load(root)
    d = d[d.carbs.notna()].sort_values(["pid", "minute"]).reset_index(drop=True)
    d["heart_change"] = d["hr_post"] - d["hr_pre"]
    load_cols = ["carbs", "protein", "fat", "fiber", "calories"]
    context = ["base", "slope30", "mean3h", "sd3h", "hour_sin", "hour_cos", "since_meal"] + (["hr_pre"] if wrist else [])
    if not wrist:                                       # glucose channels only, state before the meal without the wristband
        return {"person": d["pid"].to_numpy(), "order": d["minute"].to_numpy(),
                "Y": d[["rise", "peak", "t_peak"]].to_numpy(float),
                "channels": ["glucose rise (2 h mean)", "glucose peak", "time to peak"],
                "blocks": {"load": d[load_cols].to_numpy(float), "context": d[context].to_numpy(float),
                           "traits": d[["a1c", "male"]].to_numpy(float)}}
    return {"person": d["pid"].to_numpy(), "order": d["minute"].to_numpy(),
            "Y": d[["rise", "peak", "t_peak", "heart_change"]].to_numpy(float),
            "channels": ["glucose rise (2 h mean)", "glucose peak", "time to peak", "heart rate change"],
            "blocks": {"load": d[load_cols].to_numpy(float), "context": d[context].to_numpy(float),
                       "traits": d[["a1c", "male"]].to_numpy(float)}}


def pulse(folder, seed=0):
    """Exercise loads as events, read at wearable noise levels. Channels span heart, breathing and oxygen."""
    rng = np.random.default_rng(seed)
    rows = []
    for path in sorted(glob.glob(folder + "/e*.json")):
        d = json.load(open(path))
        cols = d["columns"]
        phase = np.array([r[1] for r in d["rows"]])
        X = {c: np.array([np.nan if r[i] is None else r[i] for r in d["rows"]], float)
             for i, c in enumerate(cols) if i >= 2}
        hr = X["HeartRate"] + rng.normal(0, 2.0, len(phase))
        rr = X["RespirationRate"] + rng.normal(0, 1.0, len(phase))
        ox = X["OxygenSaturation"] + rng.normal(0, 0.01, len(phase))
        rest = phase == "rest"
        s = d["spec"]
        k = 0
        while f"load{k}" in phase:
            on = np.where(phase == f"load{k}")[0]
            off = np.where(phase == f"gap{k}")[0]
            pre = np.arange(on[0] - 3, on[0])                       # the 15 s before the load
            gap_before = 60.0 if k == 0 else 5.0 * (phase == f"gap{k - 1}").sum()
            rows.append({
                "person": s["id"], "order": k,
                "load": [X["intensity"][on[0]]],
                "context": [hr[pre].mean() - hr[rest].mean(), rr[pre].mean() - rr[rest].mean(), gap_before, k],
                "traits": [float(s["male"]), s["age_yr"], s["height_cm"], s["weight_kg"],
                           hr[rest].mean(), rr[rest].mean()],
                "Y": [hr[on[-6:]].mean() - hr[pre].mean(),          # heart rate rise by the last 30 s
                      hr[on[-6:]].mean() - hr[off[10:14]].mean(),   # heart rate drop one minute after
                      rr[on[-6:]].mean() - rr[pre].mean(),          # breathing rate rise
                      ox[pre].mean() - ox[on[-6:]].mean()]})        # oxygen saturation fall
            k += 1
    stack = lambda key: np.array([r[key] for r in rows], float)
    return {"person": stack("person").astype(int), "order": stack("order"), "Y": stack("Y"),
            "channels": ["heart rate rise", "heart rate drop after 1 min", "breathing rate rise", "oxygen saturation fall"],
            "blocks": {"load": stack("load"), "context": stack("context"), "traits": stack("traits")}}
