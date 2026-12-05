"""Adapters: load each dataset we hold into data model v1.

Each function returns {"person", "source", "observation", "event", "coverage"} as tables.
Nothing here cleans or interprets beyond unit conversion; choices made are written into `method`.
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from schema import STREAMS, spans, table

MIN = pd.Timedelta(minutes=1)
DAY = pd.Timedelta(days=1)


def obs(person, stream, t0, t1, value, source, kind, method=None, basis="local", unit=None, event=None):
    return pd.DataFrame({"person_id": person, "stream": stream, "t_start": t0, "t_end": t1, "value": value,
                         "unit": unit if unit is not None else (STREAMS[stream][0] if stream in STREAMS else None),
                         "source_id": source, "kind": kind, "method": method, "quality": np.nan, "time_basis": basis,
                         "event_id": event})


def finish(cohort, terms, people, sources, o, events, cover):
    o = pd.concat(o, ignore_index=True)
    o = o[o["value"].notna()]
    return {"person": table("person", [(p, cohort, terms) for p in people]),
            "source": table("source", sources),
            "observation": table("observation", o),
            "event": table("event", events),
            "coverage": table("coverage", cover)}


def cgmacros(root):
    C = "cgmacros"
    src = [(f"{C}:libre", C, "Abbott FreeStyle Libre Pro glucose sensor", "clinical", "upper arm", None),
           (f"{C}:dexcom", C, "Dexcom G6 Pro glucose sensor", "clinical", "abdomen", None),
           (f"{C}:fitbit", C, "Fitbit Sense", "consumer", "wrist", None),
           (f"{C}:food-log", C, "meal photos and logged macronutrients", "self-report", None, None),
           (f"{C}:clinic", C, "study visit: blood draw and anthropometry", "reference", None, None),
           (f"{C}:intake", C, "intake questionnaire", "self-report", None, None)]
    bio = pd.read_csv(os.path.join(root, "bio.csv"))
    bio.columns = [c.strip() for c in bio.columns]
    people, o, events, cover = [], [], [], []
    for folder in sorted(glob.glob(os.path.join(root, "CGMacros-*"))):
        pid = int(folder[-3:])
        f = os.path.join(folder, f"CGMacros-{pid:03d}.csv")
        if not os.path.exists(f):
            continue
        d = pd.read_csv(f)
        d["t"] = pd.to_datetime(d["Timestamp"])
        d = d.sort_values("t").drop_duplicates("t")
        P = f"{C}:{pid:03d}"
        people.append(P)
        for col, stream, source, kind, method in [
                ("Libre GL", "glucose_interstitial", f"{C}:libre", "measured", "as released, on a one-minute grid"),
                ("Dexcom GL", "glucose_interstitial", f"{C}:dexcom", "measured", "as released, on a one-minute grid"),
                ("HR", "heart_rate", f"{C}:fitbit", "measured", "device heart rate per minute"),
                ("Calories (Activity)", "energy_active", f"{C}:fitbit", "derived", "vendor estimate per minute")]:
            if col not in d:
                continue
            x = d[d[col].notna()]
            o.append(obs(P, stream, x["t"], x["t"] + MIN, x[col].astype(float), source, kind, method))
            cover += [(P, stream, source, a, b + MIN, "recording") for a, b in spans(x["t"], 30 * MIN)]
        meals = d[d["Meal Type"].notna()]
        for k, r in enumerate(meals.to_dict("records")):
            att = {"meal_type": str(r["Meal Type"]).strip()}
            for name, col in [("energy_kcal", "Calories"), ("carbohydrate_g", "Carbs"), ("protein_g", "Protein"),
                              ("fat_g", "Fat"), ("fibre_g", "Fiber")]:
                if pd.notna(r.get(col)):
                    att[name] = float(r[col])
            events.append((f"{P}:meal:{k}", P, "meal", r["t"], r["t"], f"{C}:food-log", "reported", "local", json.dumps(att)))
        cover.append((P, "event:meal", f"{C}:food-log", d["t"].min(), d["t"].max(), "log kept, completeness unknown"))
        b = bio[bio["subject"] == pid]
        if len(b):
            b = b.iloc[0]
            num = lambda c: pd.to_numeric(b.get(c), errors="coerce")
            traits = [("age", num("Age"), f"{C}:intake", "reported", None),
                      ("sex_male", float(str(b.get("Gender")).strip().upper().startswith("M")), f"{C}:intake", "reported", None),
                      ("body_mass", num("Body weight") * 0.45359237, f"{C}:clinic", "measured", "converted from pounds"),
                      ("body_height", num("Height") * 2.54, f"{C}:clinic", "measured", "converted from inches"),
                      ("body_mass_index", num("BMI"), f"{C}:clinic", "derived", "from mass and height, as released"),
                      ("hba1c", num("A1c PDL (Lab)"), f"{C}:clinic", "measured", None),
                      ("fasting_glucose", num("Fasting GLU - PDL (Lab)"), f"{C}:clinic", "measured", None),
                      ("fasting_insulin", num("Insulin"), f"{C}:clinic", "measured", None),
                      ("triglycerides", num("Triglycerides"), f"{C}:clinic", "measured", None),
                      ("cholesterol_total", num("Cholesterol"), f"{C}:clinic", "measured", None),
                      ("cholesterol_hdl", num("HDL"), f"{C}:clinic", "measured", None),
                      ("cholesterol_ldl", num("LDL (Cal)"), f"{C}:clinic", "derived", "calculated by the lab")]
            o.append(pd.concat([obs([P], s, [pd.NaT], [pd.NaT], [v], so, k, m, basis="relative")
                                for s, v, so, k, m in traits], ignore_index=True))
    return finish(C, "CC BY-NC-SA 4.0: research only, no commercial use", people, src, o, events, cover)


def lifesnaps(root):
    C = "lifesnaps"
    sys.path.insert(0, os.path.join(HERE, "..", "exam3_lifesnaps"))
    from exam3_lifesnaps import MOOD, load
    d = load(root)
    number = {v: i + 1 for i, v in enumerate(sorted(d["id"].astype(str).unique()))}      # our own pseudonym, not the source's id
    d["P"] = d["id"].astype(str).map(lambda v: f"{C}:{number[v]:03d}")
    src = [(f"{C}:fitbit", C, "Fitbit Sense daily summaries", "consumer", "wrist", "vendor algorithms, not raw signals"),
           (f"{C}:sema", C, "SEMA3 phone check-ins", "self-report", None, None)]
    m = "vendor summary for the night ending on this date; zeros and naps under 2 h removed"
    md = "vendor summary for the calendar day; days not worn removed"
    maps = [("nremhr", "heart_rate_sleeping", m), ("rmssd", "hrv_rmssd", m), ("full_sleep_breathing_rate", "respiratory_rate", m),
            ("nightly_temperature", "skin_temperature", m), ("minutesAsleep", "sleep_duration", m),
            ("sleep_efficiency", "sleep_efficiency", m), ("resting_hr", "heart_rate_resting", md), ("bpm", "heart_rate", md),
            ("calories", "energy_total", md), ("steps", "steps", md), ("very_active_minutes", "minutes_very_active", md),
            ("sedentary_minutes", "minutes_sedentary", md)]
    o, cover = [], []
    for col, stream, method in maps:
        x = d[d[col].notna()]
        o.append(obs(x["P"], stream, x["date"], x["date"] + DAY, x[col].astype(float), f"{C}:fitbit", "derived", method))
        for P, g in x.groupby("P"):
            cover += [(P, stream, f"{C}:fitbit", a, b + DAY, "recording") for a, b in spans(g["date"], DAY)]
    for col in MOOD:
        x = d[d[col].notna()]
        stream = "mood." + col.lower().replace("/", "_")
        o.append(obs(x["P"], stream, x["date"], x["date"] + DAY, x[col].astype(float), f"{C}:sema", "reported",
                     "share of that day's check-ins choosing this mood", unit="1"))
        for P, g in x.groupby("P"):
            cover += [(P, stream, f"{C}:sema", a, b + DAY, "recording") for a, b in spans(g["date"], DAY)]
    return finish(C, "CC BY 4.0", sorted(d["P"].unique()), src, o, [], cover)


def nhanes(root):
    C = "nhanes"
    sys.path.insert(0, os.path.join(HERE, "..", "exam2_nhanes"))
    from exam2_nhanes import LAB_FILES, NAMES, read
    src = [(f"{C}:interview", C, "household interview", "self-report", None, None),
           (f"{C}:exam", C, "mobile examination centre: scale, tape, cuff", "reference", None, None),
           (f"{C}:lab", C, "NHANES laboratory", "reference", None, None)]
    demo = read(root, "DEMO")
    demo = demo[demo["RIDAGEYR"] >= 20]
    P = lambda s: C + ":" + s.astype(int).astype(str)
    one = lambda d, col, stream, source, kind, method=None, unit=None, f=lambda v: v: obs(
        P(d["SEQN"]), stream, pd.NaT, pd.NaT, f(d[col].astype(float)), source, kind, method, basis="relative", unit=unit)
    o = [one(demo, "RIDAGEYR", "age", f"{C}:interview", "reported"),
         one(demo, "RIAGENDR", "sex_male", f"{C}:interview", "reported", f=lambda v: (v == 1).astype(float))]
    keep = set(demo["SEQN"])
    bmx = read(root, "BMX")
    bmx = bmx[bmx["SEQN"].isin(keep)]
    for col, stream in [("BMXWT", "body_mass"), ("BMXHT", "body_height"), ("BMXBMI", "body_mass_index"), ("BMXWAIST", "waist")]:
        o.append(one(bmx, col, stream, f"{C}:exam", "derived" if col == "BMXBMI" else "measured",
                     "from mass and height" if col == "BMXBMI" else None))
    bpx = read(root, "BPX")
    bpx = bpx[bpx["SEQN"].isin(keep)]
    for col, stream in [("BPXSY1", "systolic_pressure"), ("BPXDI1", "diastolic_pressure")]:
        x = bpx[bpx[col] > 0]
        o.append(one(x, col, stream, f"{C}:exam", "measured", "first of up to three seated readings"))
    known = {"LBXGH": "hba1c", "LBXGLU": "fasting_glucose", "LBXIN": "fasting_insulin", "LBXTC": "cholesterol_total",
             "LBDHDD": "cholesterol_hdl", "LBDLDL": "cholesterol_ldl", "LBXTR": "triglycerides"}
    for name in LAB_FILES:
        d = read(root, name)
        d = d[d["SEQN"].isin(keep)]
        for col in [c for c in d.columns if c in NAMES]:
            stream = known.get(col, "lab." + NAMES[col].lower().replace(" ", "_"))
            o.append(one(d, col, stream, f"{C}:lab", "measured", f"NHANES variable {col}"))
    return finish(C, "public domain (US government work)", sorted(P(demo["SEQN"])), src, o, [], [])


def pulse(folder):
    C = "pulse"
    src = [(f"{C}:engine", C, "Pulse Physiology Engine 4.4.0", "simulated", None, "healthy-adult model"),
           (f"{C}:spec", C, "the volunteer's specification", "simulated", None, None)]
    epoch = pd.Timestamp("2000-01-01")
    names = {"HeartRate": "heart_rate", "RespirationRate": "respiratory_rate", "OxygenSaturation": "oxygen_saturation",
             "SkinTemperature": "skin_temperature", "CoreTemperature": "core_temperature",
             "SystolicArterialPressure": "systolic_pressure", "DiastolicArterialPressure": "diastolic_pressure",
             "CardiacOutput": "cardiac_output", "HeartStrokeVolume": "stroke_volume",
             "OxygenConsumptionRate": "oxygen_consumption", "TotalMetabolicRate": "metabolic_rate"}
    people, o, events, cover = [], [], [], []
    for path in sorted(glob.glob(folder + "/v*.json")):
        d = json.load(open(path))
        s = d["spec"]
        P = f"{C}:v{s['id']:03d}"
        people.append(P)
        rows = pd.DataFrame(d["rows"], columns=d["columns"])
        t1 = epoch + pd.to_timedelta(rows["t_s"], unit="s")
        t0 = t1 - pd.Timedelta(seconds=5)
        for col, stream in names.items():
            o.append(obs(P, stream, t0, t1, rows[col].astype(float), f"{C}:engine", "simulated", "engine output every 5 s",
                         basis="simulated"))
            cover.append((P, stream, f"{C}:engine", t0.iloc[0], t1.iloc[-1], "recording"))
        for k, (phase, g) in enumerate(rows.groupby("phase", sort=False)):
            if phase in ("easy", "hard"):
                a = epoch + pd.Timedelta(seconds=float(g["t_s"].iloc[0]) - 5)
                b = epoch + pd.Timedelta(seconds=float(g["t_s"].iloc[-1]))
                events.append((f"{P}:exercise:{phase}", P, "exercise", a, b, f"{C}:engine", "simulated", "simulated",
                               json.dumps({"intensity": 0.03 if phase == "easy" else 0.07, "unit": "fraction of maximal work rate"})))
        cover.append((P, "event:exercise", f"{C}:engine", t0.iloc[0], t1.iloc[-1], "recording"))
        traits = [("age", s["age_yr"]), ("sex_male", float(s["male"])), ("body_mass", s["weight_kg"]),
                  ("body_height", s["height_cm"]), ("body_fat_fraction", s["fat_fraction"])]
        o.append(pd.concat([obs([P], st, [pd.NaT], [pd.NaT], [v], f"{C}:spec", "simulated", None, basis="simulated")
                            for st, v in traits], ignore_index=True))
    return finish(C, "our own simulation output", people, src, o, events, cover)
