# Experiment specs, round 1: public data

Written and committed on 5 December 2026, before any of these datasets was downloaded or opened. Each spec fixes the question, what counts as the answer, the comparison, the prediction, and what the result changes. Results are added underneath later; the specs are not edited after the data is opened, and any departure is listed as a departure.

## Rules for every experiment

1. **One primary question, stated before the data is opened.** Everything else is labelled secondary or exploratory.
2. **A named simple baseline.** A result means nothing without the number a naive method gets.
3. **Only what would be known at the time.** A feature may use nothing from after the moment it claims to forecast from. Windows are defined from the load, never from the outcome.
4. **People are the unit.** Repeated tests or sessions from one person stay on the same side of every split. Intervals come from resampling people.
5. **Sensor noise at wearable level** is added when a lab-grade signal stands in for a wrist sensor: 2 beats per minute per heart rate reading, 1 breath per minute per breathing rate reading.
6. **Power is stated.** For each sample size, the smallest effect that could be seen is given, so a null is read correctly.
7. **A prediction with numbers**, so being wrong is visible.
8. **A decision attached.** Each outcome moves a named line in the architecture document.
9. **Unknown is not negative**, and nothing individual leaves the workspace: aggregate results only.

## Experiment 4: does the easy part of a load reveal fitness in real people?

**Data.** Treadmill maximal exercise tests, University of Málaga (PhysioNet, version 1.0.1): 992 graded tests from 857 people, with heart rate, oxygen use, carbon dioxide output, breathing rate and ventilation breath by breath, treadmill speed, and age, sex, height and weight.

**Why.** Simulation 1 found that an easy load reveals the body, but Pulse's people have no fitness level. Here fitness is measured directly, as peak oxygen use, in real people.

**Hidden quantity.** Peak oxygen use per kilogram: the highest 30-second average of oxygen use in a test, divided by weight. A wearable cannot measure it.

**What a wearable could see.** Heart rate and breathing rate, with noise added (rule 5), during the easy part of the test only. The easy part is the warm-up plus the first three minutes after the speed starts to rise. This window is fixed from the speed traces alone, before any heart rate or oxygen value is read. Adults aged 18 and over form the main analysis; all ages are a sensitivity check.

**Primary question.** Does the heart rate response in the easy part improve the estimate of peak oxygen use beyond a four-item questionnaire (age, sex, height, weight)?

**Comparison.** Out-of-person skill (share of squared error removed against guessing the average) of a ridge model, tenfold by person, for:

1. questionnaire only
2. questionnaire + heart rate at the end of the warm-up
3. questionnaire + easy-part heart rate response (level at the end of the window, rise per km/h, time to half rise)
4. easy-part response alone
5. model 3 + easy-part breathing rate response

**Primary result.** Skill of model 3 minus skill of model 1, with a 95% interval from resampling people. Supported if the lower end is above 0.02.

**Secondary questions.**

- *Stability.* In people with two or more tests: is the easy-part response repeatable between a person's first and second test (intraclass correlation), and is it more or less repeatable than warm-up heart rate?
- *Change.* In the same people: does a change in easy-part response between tests go with a change in peak oxygen use?
- *Across systems.* Does the heart's easy-part response improve the estimate of the breathing response (ventilation at the end of the window) beyond the questionnaire?

**Power.** With about 700 adults, a skill gain of 0.02 is detectable. With about 100 people tested twice, a repeatability difference of 0.2 or a correlation of 0.3 is detectable; smaller is not.

**Predictions.**

| Quantity | Prediction |
| --- | --- |
| Skill of questionnaire only | 0.25 to 0.45 |
| Gain from the easy-part response (primary) | 0.05 to 0.20; supported |
| Easy-part response alone | below questionnaire only |
| Repeatability of the easy-part response | above 0.5, and at least as high as warm-up heart rate |
| Change in response against change in fitness | correlation between -0.2 and -0.5 |
| Heart response adds to breathing response beyond questionnaire | yes, gain above 0.03 (unlike Pulse, where it added nothing) |

**What it changes.** If supported: "a short standard protocol can be worth a sensor" moves from simulation-only to observed in real people, and a daily easy load stays in the Phase 1 protocol with fitness as its first readout. If the stability and change questions hold: personal strength of response gets a second chance as a piece of the picture, measured between visits. If not supported: the daily load has to earn its place some other way.

**Threats.** The participants are amateur and professional athletes, fitter than the people the hardware is for. Heart rate is from lab equipment, with noise added. The tests are maximal; only the easy part is used, and no maximal effort is proposed for anyone. Time between a person's tests is not given.

## Experiment 5: do responses to different kinds of load share a personal trait?

**Data.** Wearable Device Dataset from Induced Stress and Structured Exercise Sessions (PhysioNet, version 1.0.1): Empatica E4 wrist recordings of pulse wave, motion, skin conductance and skin temperature from healthy adults aged 18 to 30 in three sessions: mental stress (36 people), steady cycling (30) and sprints (31), with button-press tags for the phases, self-rated stress, and age, height and weight.

**Why.** The working hypothesis says the holistic part of a person lives in links between responses. CGMacros gave one early sign across glucose and heart. This asks it directly: three kinds of load, the same people.

**Responses.** For each session, from the tagged phases: heart rate rise (load minus the preceding baseline), heart rate fall in the first minute after the load, skin conductance rise, skin temperature change. The heart rate is the wristband's own estimate; a session's response is used only if at least 60% of its load phase has a heart rate value. Two protocol versions exist, so each response is standardised within version.

**Primary question.** Across people, does the heart rate rise under one kind of load go with the heart rate rise under another?

**Primary result.** The rank correlation across people for three pre-named pairs, each with a 95% interval from resampling people: stress with steady cycling, steady cycling with sprints, stress with sprints. Supported for a pair if the lower end is above zero.

**Secondary questions.**

- *Levels.* Is resting heart rate repeatable across the three sessions? This is the reference: a level is expected to repeat.
- *Other channels.* The same three pairs for skin conductance rise and for heart rate fall after the load.
- *How many traits.* With the responses of all sessions side by side, how many shared directions stand above chance, and how much does the first one explain?
- *What skin conductance adds.* How much of a person's skin conductance rise is explained by their heart rate rise in the same session?
- *Self-report.* Within a person's stress session, does self-rated stress move with heart rate and skin conductance across phases?

**Power.** With 25 to 30 people in a pair, a correlation of 0.5 is detectable about four times in five. A correlation of 0.3 will usually be missed. A null here means "not large", not "absent".

**Predictions.**

| Quantity | Prediction |
| --- | --- |
| Resting heart rate across sessions | correlation above 0.6 |
| Heart rate rise: steady cycling with sprints | 0.3 to 0.6; supported |
| Heart rate rise: stress with either exercise | below 0.3; not supported |
| Skin conductance rise across sessions | 0.3 to 0.6 for at least two of three pairs |
| Shared directions | one or two, the first explaining 25 to 40% |
| Skin conductance explained by heart rate, same session | below 0.2 |
| Self-rated stress with heart rate, within person | median correlation 0.2 to 0.5 |

**What it changes.** If physical loads share a trait and mental stress does not: "traits shared across body systems" is kept, but scoped by kind of load, and the picture of the person needs at least two response traits. If skin conductance is mostly unexplained by heart rate and repeats across sessions: it becomes the next sensor to validate after skin temperature. If nothing repeats except levels: the hypothesis loses its second chance at this sample size and waits for a larger dataset.

**Threats.** Wrist pulse sensing is poor during cycling; the coverage rule may remove many sessions, and the count removed is reported. Thirty people is few. Young healthy adults only. The two protocol versions differ in timing.

## Experiment 6: seizure data feasibility audit

**Data.** My Seizure Gauge long-term wearable data (Zenodo record 17380899, version 1, CC BY 4.0): eight participant archives and a small seizure-times file.

**Question.** Can a chronological forecasting pilot be run on this release at all? No forecasting performance is computed in this experiment.

**Steps.**

1. Read the file listings of every archive without downloading the archives. Record sessions, channels and sizes.
2. For one participant archive, record channel types and rates, recording spans and gaps, and how the seizure times are labelled and which clock they use.
3. Match seizure times to the wearable clock only on documented grounds. Never by file name or assumed time zone.
4. Count: days with at least 70% heart rate coverage; labelled seizures; lead seizures (at least four hours after the previous one); lead seizures whose preceding 24 hours have at least 70% heart rate coverage. Sensor-off time and unlabelled time are unknown, not seizure-free.

**Go criteria, fixed now.** For the participant audited: the clock match is documented; at least 60 covered days; at least 10 eligible lead seizures. The same counts are reported at 50% and 90% coverage and at 5 and 20 seizures, to show how sensitive the answer is.

**Prediction.** Raw pulse, motion, skin conductance and temperature are present in most sessions. The clock match is the most likely point of failure. Go at the stated criteria: more likely than not, about 60%.

**What it changes.** Go: seizure risk becomes a runnable first clinical forecast, with the sensor-by-sensor comparison as the pilot. No-go: the exact blocker is reported and SeizeIT2 is audited instead.

**Threats.** Event timestamps are sensitive even in public data: only counts leave the workspace. One participant is a test of the pipeline, not of the idea.

## Experiment 7: a second meal world

**Data.** BIG IDEAs Lab Glycemic Variability and Wearable Device Data (PhysioNet, version 1.1.3): 16 adults with a Dexcom G6 and an Empatica E4 for 8 to 10 days, food logs, and a standard breakfast every other day.

**Primary question.** How much of the glucose response to the identical breakfast is the person? The measure is the share of variance in the two-hour rise that lies between people, across each person's repeated standard breakfasts.

**Secondary questions.** Does the event model converged on CGMacros (state before the meal, traits, personal level, the meal) converge again here? Do the standings in the memory predict which pieces are kept? Do raw wrist signals before the meal add anything?

**Power.** Sixteen people with about four standard breakfasts each. The harness at 16 people misses most planted mechanisms, so the harness run is secondary and is read against a known-answer test of the same size.

**Predictions.**

| Quantity | Prediction |
| --- | --- |
| Share of the standard-breakfast response that is between people | 0.4 to 0.6 |
| Pieces kept by the harness | state before the meal and personal level; the meal and traits uncertain at this size |
| Raw wrist signals before the meal | no gain |

**What it changes.** A between-person share near one half says a personal level is real for an identical load, with meal-logging error removed. If the CGMacros pieces are kept again, they move from "confirmed on one dataset" to "confirmed".

**Threats.** Sixteen people, all with raised but sub-diabetic glucose. Breakfast timing comes from the food log.

## Harness round 3: the shape of the errors, and a measured noise floor

**Diagnosis.** On CGMacros meals the 80% intervals held 85% of exam results in both rounds. On invented worlds with bell-curve noise the same code holds 80 to 81%. So the size of the spread is estimated honestly, and the shape is wrong for real meals.

**Root-cause hypothesis.** Forecast errors on real meals have heavier tails than a bell curve.

**Change.** A new piece, "heavy tails": the forecast keeps its centre and spread, and the weight of its tails is fitted on calibration events. It pays the same rent as any other piece.

**Known-answer check first.** A new invented world with heavy-tailed noise must grow the piece; the six existing worlds with bell-curve noise must not.

**Second change.** The noise floor is measured in every run: placebo pieces (real columns with their rows shuffled) are offered, and a piece must beat the larger of the rent and the 95th percentile of placebo gains. This follows the regularised self-improvement paper, where the acceptance threshold comes from repeated evaluations of the unchanged harness.

**Predictions.**

| Quantity | Prediction |
| --- | --- |
| Heavy tails grown on CGMacros | yes, in at least 4 of 6 runs |
| Coverage of 80% intervals on the exam | 0.78 to 0.82 |
| Exam gain over round 2 (0.249 nats) | at least 0.01 nats |
| Noise floor on CGMacros selection events | at or below the rent of 0.002 nats |

**What it changes.** If coverage reaches its nominal width, the release gate gains a calibration condition that the model can pass. If the measured floor is above the rent, every earlier acceptance near the rent is re-examined.

## Where the predictions are kept

`research/specs/register_round1.py` wrote every prediction above into `research/harness/memory.json` before any of these datasets was downloaded. Outcomes are filled in by the analysis scripts.
