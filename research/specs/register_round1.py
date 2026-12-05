"""Register the round 1 predictions in the harness memory. Run once, before any of the data is opened."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "harness"))
import memory as M

mem = M.load()
V = lambda rc, q, w, why, lo=None, hi=None: M.predict_value(mem, rc, q, w, why, lo, hi)

# Experiment 4: treadmill tests
RC = "A short standard load reveals hidden capacity that rest and a questionnaire do not"
W = "treadmill tests (Malaga)"
V(RC, "skill of questionnaire only for peak oxygen use", W, "age, sex, height and weight explain part of fitness in athletes", 0.25, 0.45)
V(RC, "gain in skill from easy-part heart response over questionnaire", W, "Simulation 1 found the easy load carried the hidden quantity; fitter people run the same speed at a lower heart rate", 0.05, 0.20)
V(RC, "skill of easy-part heart response alone minus questionnaire only", W, "the response without body size should do worse than the questionnaire", None, 0.0)
RC2 = "Strength of response is a stable personal trait when measured between visits"
V(RC2, "repeatability of easy-part heart response between a person's tests", W, "CGMacros and LifeSnaps found no personal slopes within weeks; between visits the trait should show", 0.5, None)
V(RC2, "repeatability of easy-part response minus repeatability of warm-up heart rate", W, "a response to a fixed load should be at least as stable as a resting level taken before a maximal test", 0.0, None)
V(RC2, "correlation of change in easy-part response with change in peak oxygen use", W, "getting fitter lowers heart rate at a fixed speed", -0.5, -0.2)
RC3 = "Responses of different body systems to one load are linked within a person"
V(RC3, "gain in skill for breathing response from heart response beyond questionnaire", W, "Pulse found no link beyond body size; real people vary in fitness, which moves both", 0.03, None)

# Experiment 5: stress and exercise sessions
W = "stress and exercise sessions (E4)"
V(RC3, "correlation of heart rate rise: steady cycling with sprints", W, "two physical loads should share a fitness trait", 0.3, 0.6)
V(RC3, "correlation of heart rate rise: mental stress with steady cycling", W, "mental and physical loads act through different routes", None, 0.3)
V(RC3, "correlation of heart rate rise: mental stress with sprints", W, "mental and physical loads act through different routes", None, 0.3)
V(RC3, "pairs of sessions (of 3) where skin conductance rise correlates between 0.3 and 0.6", W, "sweat response has a strong personal component", 2, 3)
V(RC3, "share of response variance explained by the first shared direction", W, "one or two shared traits, the first moderate", 0.25, 0.40)
V(RC3, "number of shared directions above chance", W, "one or two", 1, 2)
RC4 = "Levels repeat across days more than responses do"
V(RC4, "correlation of resting heart rate across sessions (median of pairs)", W, "resting level is the most repeatable wearable quantity (LifeSnaps: 0.66 between people)", 0.6, None)
RC5 = "Skin conductance carries information that heart rate does not"
V(RC5, "share of skin conductance rise explained by heart rate rise, same session (median)", W, "different branches of the nervous system", None, 0.2)
RC6 = "Self-report tracks body signals only weakly"
V(RC6, "median within-person correlation of self-rated stress with heart rate across phases", W, "Exam 3 found mood barely readable from signals; a strong acute stressor should do better", 0.2, 0.5)

# Experiment 6: seizure audit
RC7 = "A public dataset supports a chronological seizure-risk pilot"
W = "My Seizure Gauge (one participant)"
V(RC7, "go at the stated criteria (1 yes, 0 no)", W, "raw signals are present in most sessions; the clock match is the likely failure; about 60% go", 1, 1)

# Experiment 7: second meal world
RC8 = "A person has their own level of response to an identical load"
W = "BIG IDEAs standard breakfasts"
V(RC8, "share of standard-breakfast glucose rise variance between people", W, "CGMacros grew a personal level in 6 of 6 runs; identical meals remove logging error", 0.4, 0.6)
M.predict(mem, RC8, "personal level", "BIG IDEAs meals", "grown in 6 of 6 runs on CGMacros", True)
M.predict(mem, "State before a load changes the response", "context", "BIG IDEAs meals", "grown in 6 of 6 runs on CGMacros", True)
M.predict(mem, "Raw wrist signals before a meal add to its forecast", "wrist signals", "BIG IDEAs meals", "heart rate before the meal added little on CGMacros beyond glucose state", False)

# Harness round 3: the shape of the errors
RC9 = "Forecast errors on real meals have heavier tails than a bell curve"
M.propose(mem, RC9, {"coverage_80 on CGMacros, rounds 1 and 2": [0.854, 0.849],
                     "coverage_80 on invented worlds with bell-curve noise": [0.802, 0.811, 0.804]},
          "offer a piece that gives the forecast heavier tails, with the weight of the tails fitted on calibration events",
          "CGMacros meals")
M.predict(mem, RC9, "heavy tails", "CGMacros meals round 3",
          "intervals are honest when the invented noise is bell-shaped and too wide on real meals, so the size of the spread is right and its shape is wrong", True)
V(RC9, "coverage of 80% intervals on the exam with the grown model", "CGMacros meals round 3", "a fitted tail weight should bring intervals to their nominal width", 0.78, 0.82)
V(RC9, "exam gain in nats over round 2 (0.249)", "CGMacros meals round 3", "a better error shape should pay in log score", 0.01, None)
RC10 = "The fixed rent is above the gain a meaningless piece can show by luck"
M.propose(mem, RC10, {"rent": 0.002, "measured noise floor": None},
          "measure the noise floor in every run from placebo pieces and charge the larger of rent and floor",
          "all event worlds")
V(RC10, "95th percentile of placebo-piece gains on CGMacros selection events, in nats", "CGMacros meals round 3", "ridge shrinks useless columns, so placebo gains should sit at or below zero", None, 0.002)
M.save(mem)
print(M.report(mem)["predictions_judged"], "judged;", sum(1 for e in mem["entries"] for a in e["attempts"] if a["observed"] is None), "open predictions;", len(M.report(mem)["open_proposals"]), "open proposals")
