"""Data model v1: the measurement and provenance layer.

Everything the project knows about a person enters through five tables. Models read from them and
write to a sixth (estimate), never back into the first five.

  person       who (a study-scoped pseudonym), from which cohort, under which terms of use
  source       what produced a record: a device, an instrument, a lab, an app, the person, a simulator
  observation  one value of one stream over one interval of time, with unit, source, kind and,
               where the source gives one, a quality between 0 and 1
  event        something that happened or was done: a meal, an exercise bout, a seizure, a clinic visit
  coverage     when a stream (or an event log) was actually being recorded
  estimate     what a model said: mean, spread, model version, inputs used, whether it abstained

Three rules the tables enforce
  1. Measured, reported, derived and simulated are different kinds and are never mixed.
  2. Missing is not zero and not "nothing happened". Only a coverage row says a stream was being
     recorded; outside coverage the state is unknown.
  3. Every record names its source, and every source has a trust grade.
"""
import numpy as np
import pandas as pd

KINDS = ["measured", "reported", "derived", "simulated"]
GRADES = ["reference", "clinical", "consumer", "self-report", "simulated"]      # trust tier of a source
TIME_BASES = ["utc", "local", "date-shifted", "relative", "simulated"]         # what the timestamps mean
COVERAGE_STATES = ["recording", "log kept, completeness unknown"]

COLUMNS = {
    "person": ["person_id", "cohort", "use_terms"],
    "source": ["source_id", "cohort", "what", "grade", "body_site", "detail"],
    "observation": ["person_id", "stream", "t_start", "t_end", "value", "unit", "source_id", "kind",
                    "method", "quality", "time_basis", "event_id"],
    "event": ["event_id", "person_id", "event_type", "t_start", "t_end", "source_id", "kind", "time_basis",
              "attributes"],
    "coverage": ["person_id", "what", "source_id", "t_start", "t_end", "state"],
    "estimate": ["person_id", "target", "t_start", "t_end", "mean", "spread", "model", "inputs", "abstained"],
}

# stream -> (canonical unit in UCUM, lowest plausible, highest plausible, what one value means)
STREAMS = {
    "heart_rate":            ("/min", 25, 240, "mean over the interval"),
    "heart_rate_sleeping":   ("/min", 25, 150, "mean over the night's non-REM sleep"),
    "heart_rate_resting":    ("/min", 25, 150, "device's resting estimate for the day"),
    "hrv_rmssd":             ("ms", 3, 300, "beat-to-beat variability over the night"),
    "respiratory_rate":      ("/min", 4, 70, "mean over the interval"),
    "oxygen_saturation":     ("1", 0.5, 1.0, "fraction, mean over the interval"),
    "skin_temperature":      ("Cel", 20, 42, "mean over the interval"),
    "core_temperature":      ("Cel", 33, 42, "mean over the interval"),
    "glucose_interstitial":  ("mg/dL", 30, 500, "sensor reading"),
    "glucose_blood":         ("mg/dL", 30, 600, "blood sample"),
    "steps":                 ("{steps}", 0, 100000, "count over the interval"),
    "energy_active":         ("kcal", 0, 10000, "sum over the interval"),
    "energy_total":          ("kcal", 0, 12000, "sum over the interval"),
    "minutes_very_active":   ("min", 0, 1440, "sum over the day"),
    "minutes_sedentary":     ("min", 0, 1440, "sum over the day"),
    "sleep_duration":        ("min", 0, 1440, "one night"),
    "sleep_efficiency":      ("%", 0, 100, "one night"),
    "systolic_pressure":     ("mm[Hg]", 60, 260, "one reading or mean"),
    "diastolic_pressure":    ("mm[Hg]", 30, 160, "one reading or mean"),
    "cardiac_output":        ("L/min", 1, 40, "mean over the interval"),
    "stroke_volume":         ("mL", 20, 250, "mean over the interval"),
    "oxygen_consumption":    ("mL/min", 50, 7000, "mean over the interval"),
    "metabolic_rate":        ("W", 20, 3000, "mean over the interval"),
    "body_mass":             ("kg", 25, 300, "one measurement"),
    "body_height":           ("cm", 120, 220, "one measurement"),
    "body_mass_index":       ("kg/m2", 10, 80, "one measurement"),
    "waist":                 ("cm", 40, 200, "one measurement"),
    "body_fat_fraction":     ("1", 0.02, 0.7, "one measurement"),
    "age":                   ("a", 0, 110, "at enrolment"),
    "sex_male":              ("1", 0, 1, "1 male, 0 female, as recorded by the source"),
    "hba1c":                 ("%", 3, 20, "blood sample"),
    "fasting_glucose":       ("mg/dL", 30, 600, "blood sample, fasting"),
    "fasting_insulin":       ("u[IU]/mL", 0, 700, "blood sample, fasting"),
    "cholesterol_total":     ("mg/dL", 50, 700, "blood sample"),
    "cholesterol_hdl":       ("mg/dL", 5, 250, "blood sample"),
    "cholesterol_ldl":       ("mg/dL", 5, 500, "blood sample"),
    "triglycerides":         ("mg/dL", 10, 6000, "blood sample"),
    "mood_share":            ("1", 0, 1, "share of the day's check-ins that chose this mood"),
}
PREFIXES = {"lab.": "a laboratory value not yet in the vocabulary; unit as given by the source",
            "mood.": "one mood from a check-in app; unit 1 (share of check-ins)"}


def table(name, rows):
    d = pd.DataFrame(rows, columns=COLUMNS[name]) if not isinstance(rows, pd.DataFrame) else rows
    return d.reindex(columns=COLUMNS[name])


def stream_spec(stream):
    if stream in STREAMS:
        return STREAMS[stream]
    if stream.startswith("mood."):
        return STREAMS["mood_share"]
    return None


def validate(t):
    """Returns a list of (table, problem, count). An empty list means the tables obey the model."""
    out = []

    def add(tab, problem, n):
        if n:
            out.append((tab, problem, int(n)))

    o, e, c, p, s = t["observation"], t["event"], t["coverage"], t["person"], t["source"]
    add("observation", "kind not one of " + "/".join(KINDS), (~o["kind"].isin(KINDS)).sum())
    add("observation", "time basis not recognised", (~o["time_basis"].isin(TIME_BASES)).sum())
    add("observation", "no value", o["value"].isna().sum())
    add("observation", "ends before it starts", (o["t_end"] < o["t_start"]).sum())
    add("observation", "source not in source table", (~o["source_id"].isin(s["source_id"])).sum())
    add("observation", "person not in person table", (~o["person_id"].isin(p["person_id"])).sum())
    add("observation", "derived without a method", ((o["kind"] == "derived") & o["method"].isna()).sum())
    add("observation", "same person, stream, source and start time twice",
        o.duplicated(["person_id", "stream", "source_id", "t_start"]).sum())
    known = o["stream"].map(lambda x: stream_spec(x) is not None)
    add("observation", "stream not in the vocabulary (allowed under lab.)", (~known & ~o["stream"].str.startswith("lab.")).sum())
    add("observation", "unit missing", o["unit"].isna().sum())
    add("observation", "quality given but not between 0 and 1", ((o["quality"] < 0) | (o["quality"] > 1)).sum())
    for stream, g in o[known].groupby("stream"):
        unit, lo, hi, _ = stream_spec(stream)
        add("observation", f"{stream}: unit is not {unit}", (g["unit"] != unit).sum())
        add("observation", f"{stream}: value outside {lo} to {hi}", ((g["value"] < lo) | (g["value"] > hi)).sum())
    add("event", "kind not recognised", (~e["kind"].isin(KINDS)).sum())
    add("event", "ends before it starts", (e["t_end"] < e["t_start"]).sum())
    add("event", "source not in source table", (~e["source_id"].isin(s["source_id"])).sum())
    add("event", "duplicate event id", e["event_id"].duplicated().sum())
    add("coverage", "state not recognised", (~c["state"].isin(COVERAGE_STATES)).sum())
    add("coverage", "ends before it starts", (c["t_end"] < c["t_start"]).sum())
    add("source", "grade not one of " + "/".join(GRADES), (~s["grade"].isin(GRADES)).sum())
    add("person", "duplicate person id", p["person_id"].duplicated().sum())
    # rule 2: an observation outside any coverage row of its stream and source is a modelling error
    cov = c.groupby(["person_id", "what", "source_id"]).agg(a=("t_start", "min"), b=("t_end", "max")).reset_index()
    m = o[o["t_start"].notna()].merge(cov, left_on=["person_id", "stream", "source_id"],
                                      right_on=["person_id", "what", "source_id"], how="left")
    add("observation", "timed observation with no coverage row for its stream", m["a"].isna().sum())
    add("observation", "timed observation outside its stream's coverage", ((m["t_start"] < m["a"]) | (m["t_start"] > m["b"])).sum())
    return out


def spans(times, max_gap):
    """Turn sorted timestamps into [start, end] intervals, breaking wherever the gap exceeds max_gap."""
    times = pd.Series(pd.to_datetime(times)).sort_values().reset_index(drop=True)
    if times.empty:
        return []
    brk = times.diff() > max_gap
    grp = brk.cumsum()
    return [(g.iloc[0], g.iloc[-1]) for _, g in times.groupby(grp)]
