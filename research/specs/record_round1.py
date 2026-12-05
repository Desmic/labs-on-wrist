"""Fill in the round 1 predictions from the results files. Run after each experiment; safe to run again."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "harness"))
import memory as M

mem = M.load()
R = lambda *p: json.load(open(os.path.join(HERE, "..", *p)))
rec = lambda w, q, v, i=None, note=None: M.record_value(mem, w, q, v, i, note)

p4 = os.path.join(HERE, "..", "exp4_treadmill", "results.json")
if os.path.exists(p4):
    r = R("exp4_treadmill", "results.json")
    W, p, b = "treadmill tests (Malaga)", r["primary"], r["between_tests"]["all pairs"]
    rec(W, "skill of questionnaire only for peak oxygen use", p["skill"]["1 questionnaire"])
    rec(W, "gain in skill from easy-part heart response over questionnaire", p["gain_model3_over_model1"], p["gain_interval"],
        "most of the gain is already in heart rate while walking; the response adds %.3f beyond it" % p["gain_model3_over_model2"])
    rec(W, "skill of easy-part heart response alone minus questionnaire only", p["model4_minus_model1"])
    rec(W, "repeatability of easy-part heart response between a person's tests", b["hr_end"]["icc"], b["hr_end"]["interval"])
    rec(W, "repeatability of easy-part response minus repeatability of warm-up heart rate", b["hr_end_minus_hr_warm"]["difference"], b["hr_end_minus_hr_warm"]["interval"])
    rec(W, "correlation of change in easy-part response with change in peak oxygen use", b["change"]["corr_change_hr_end_with_change_peak_oxygen"], b["change"]["interval"],
        "peak oxygen use itself repeats only %.2f between a person's tests" % b["vo2_peak"]["icc"])
    rec(W, "gain in skill for breathing response from heart response beyond questionnaire", r["across_systems"]["gain_beyond_questionnaire"], r["across_systems"]["interval"])

p5 = os.path.join(HERE, "..", "exp5_loads", "results.json")
if os.path.exists(p5):
    r = R("exp5_loads", "results.json")
    W = "stress and exercise sessions (E4)"
    note = ("the wristband detected beats in about %d%% of cycling time and %d%% of sprint time, and the reference check failed; "
            "heart results during exercise are not interpretable" % (100 * r["sessions_used"]["cycling"]["median_share_of_load_with_detected_beats"],
                                                                     100 * r["sessions_used"]["sprints"]["median_share_of_load_with_detected_beats"]))
    h = r["primary_heart_rate_rise"]
    rec(W, "correlation of heart rate rise: steady cycling with sprints", h["cycling with sprints"]["corr"], h["cycling with sprints"]["interval"], note)
    rec(W, "correlation of heart rate rise: mental stress with steady cycling", h["stress with cycling"]["corr"], h["stress with cycling"]["interval"], note)
    rec(W, "correlation of heart rate rise: mental stress with sprints", h["stress with sprints"]["corr"], h["stress with sprints"]["interval"], note)
    e = r["skin_conductance_rise"]
    rec(W, "pairs of sessions (of 3) where skin conductance rise correlates between 0.3 and 0.6", sum(0.3 <= v["corr"] <= 0.6 for v in e.values()))
    d = r["shared_directions"]["heart rise, heart fall, skin conductance rise"]
    rec(W, "share of response variance explained by the first shared direction", d["share_first"], None, "not above chance (%.3f)" % d["share_first_by_chance_95"])
    rec(W, "number of shared directions above chance", d["directions_above_chance"], None, note)
    rec(W, "correlation of resting heart rate across sessions (median of pairs)", r["median_of_pairs"]["resting_heart_rate"], None, note)
    rec(W, "share of skin conductance rise explained by heart rate rise, same session (median)", r["skin_conductance_explained_by_heart_rate_same_session"]["median_share"], None, note)
    s = r["self_rated_stress_within_person"]["hr"]
    rec(W, "median within-person correlation of self-rated stress with heart rate across phases", s["median_corr"], s["quartiles"])

p3 = os.path.join(HERE, "..", "harness", "results_events_cgmacros_round3.json")
if os.path.exists(p3):
    r = R("harness", "results_events_cgmacros_round3.json")
    W = "CGMacros meals round 3"
    M.record(mem, W, r)
    rec(W, "coverage of 80% intervals on the exam with the grown model", r["mean"]["coverage_80"])
    rec(W, "exam gain in nats over round 2 (0.249)", round(r["mean"]["exam_nats"] - 0.249, 4))
    rec(W, "95th percentile of placebo-piece gains on CGMacros selection events, in nats", r["mean"]["placebo_gain_95"], None,
        "largest single placebo gain %.5f" % r["mean"]["placebo_gain_max"])
p6 = os.path.join(HERE, "..", "exp6_seizure_audit", "results_1869.json")
if os.path.exists(p6):
    r = R("exp6_seizure_audit", "results_1869.json")
    c = r["criteria"]
    go = int(c["at_least_60_covered_days"] and c["at_least_10_eligible_lead_seizures"] and c["clock_match_documented_in_release"])
    rec("My Seizure Gauge (one participant)", "go at the stated criteria (1 yes, 0 no)", go, None,
        "counts pass (%d covered days, %d eligible lead seizures); the seizure-time file is bare numbers and its clock is not documented in the release"
        % (r["at_70_percent"]["covered_days"], r["at_70_percent"]["eligible_lead_seizures"]))

p7 = os.path.join(HERE, "..", "exp7_meals2", "results.json")
p7h = os.path.join(HERE, "..", "harness", "results_events_bigideas.json")
if os.path.exists(p7) and os.path.exists(p7h):
    r, h = R("exp7_meals2", "results.json"), R("harness", "results_events_bigideas.json")
    rec("BIG IDEAs standard breakfasts", "share of standard-breakfast glucose rise variance between people",
        r["primary"]["between_person_share"], r["primary"]["interval"],
        "%d people, %d breakfasts; for all meals the share is %.2f" % (r["primary"]["people"], r["primary"]["meals"],
                                                                      r["secondary"]["all meals, rise"]["between_person_share"]))
    for e in mem["entries"]:
        for a in e["attempts"]:
            if a.get("family") == "wrist signals" and a["provenance"]["world"] == "BIG IDEAs meals" and a["observed"] is None:
                nw = R("harness", "results_events_bigideas_no_wrist.json")["mean_exam_skill_per_channel"]
                w = h["mean_exam_skill_per_channel"]
                a["observed"] = {"exam skill with heart rate before the meal": {k: w[k] for k in nw}, "without": nw,
                                 "note": "the two sets of runs grew different models, so the comparison cannot isolate the wristband input"}
                a["prediction_held"] = None
    M.record(mem, "BIG IDEAs meals", h)
M.save(mem)
rep = M.report(mem)
print(rep["predictions_held"], "of", rep["predictions_judged"], "predictions held")
for a in rep["attempts"]:
    if "quantity" in a and a["observed"] is not None:
        print(("held  " if a["held"] else "MISSED"), a["world"][:22].ljust(22), a["quantity"][:78].ljust(78), a["predicted_range"], a["observed"])
