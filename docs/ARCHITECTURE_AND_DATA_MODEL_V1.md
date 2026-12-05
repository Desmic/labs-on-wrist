# Architecture and data model v1

5 December 2026. The live version with comments is at <https://claude.ai/artifact/PPzyNdozq7iRAVTBVLYSwF>.

## At a glance

The data model is fixed at version 1, and the architecture is fixed in shape: one measurement layer, one shared picture of the person, and many narrow forecasts that each pass their own exam. Four parts of that picture are confirmed by data. The rest is marked provisional and has a named experiment that will settle it. Nothing here needs volunteers; everything rests on public data and simulation.

| Item | Status | Basis |
| --- | --- | --- |
| Data model: five input tables and one output table | Decided, v1 | Four datasets loaded through it: 11,485 people, 3.3 million observations |
| "Holistic" means one shared picture of the person feeding many narrow forecasts, not one score | Decided | Harness results on nights and meals; the research handoff argues the same |
| Model class: a structured shared model plus a personal level. No deep network yet | Decided for now | Free-form models lost on every exam so far |
| Personal baseline for every stream | Confirmed | LifeSnaps, CGMacros |
| The state just before a load, and the person's traits on paper | Confirmed on one dataset | CGMacros, 6 of 6 runs each |
| A stream's own recent past, and what the person did that day | Confirmed on one dataset | LifeSnaps, 6 of 6 and 5 of 6 runs |
| Traits shared across body systems | Early sign | CGMacros: one shared trait gives half of a personal level's worth |
| Personal strength of response; state-dependent response; links between daily streams | Not supported yet | Offered and turned down on real data |
| Slow drift over months; calibration against clinic equipment | Untested | Needs long records or Phase 1 |
| Scoring: forecasts are a mean and a spread, judged once on held-out days and people | Decided | Harness v1 |
| How the design changes: the growth harness, with predictions written first | Decided | Harness v1 and its memory |
| First clinical forecast to attempt | Open, founder's call | Candidate: seizure risk on public data |
| Hardware: a pulse sensor is the minimum; motion alone is not enough; a short protocol can be worth a sensor | Provisional | LifeSnaps, Pulse simulation |

## Evidence so far

Nine experiments have been run, all on public data or simulation. Details are in [WORLD_MODEL_DESIGN_V0.md](WORLD_MODEL_DESIGN_V0.md).

| Experiment | Data | Finding the design rests on |
| --- | --- | --- |
| Simulation 0 | Invented bodies | Slow changes need months of data to see; a shared model beats a personal one at 12 weeks |
| Exam 1 | CGMacros: 44 people, 1,464 meals | A personal baseline lifts meal forecasts from skill 0.02 to 0.35; two glucose sensors agree on change better than on level |
| Exam 2 | NHANES: 8,192 adults, 53 lab values | Wrist motion adds at most 0.03 to explaining any lab value; a scale, tape and cuff add far more |
| Exam 3 | LifeSnaps: 71 people, 2 to 3 months | A heart-rate baseline is known within a week; motion cannot stand in for a pulse sensor; the watch does not know mood |
| Harness v0 | Invented worlds, LifeSnaps nights | Found 44 of 44 planted mechanisms. On real nights: each stream's own past plus the day's actions, and no links between streams |
| Simulation 1 | Pulse: 40 virtual adults | Three minutes of easy exercise lifted the estimate of metabolic rate from 0.18 to 0.88 with nothing asked of the person |
| Harness v1 | Invented event worlds | Found 59 of 60 planted mechanisms and none of 256 unplanted ones; too few events per person breaks it |
| Harness v1 | CGMacros meals | The forecast is built from the state before the meal, traits on paper, a personal level, and the meal. One trait shared by glucose and heart responses is worth half a personal level |
| Memory test | Invented event worlds | A record of past attempts did not clearly help as a prior on small data; it did help decide which new piece to write |

No result yet comes from the project's own volunteers, from clinic-grade reference equipment, or from anyone followed for more than three months.

## Data model v1: the measurement and provenance layer

Everything known about a person enters through five tables. Models read from them and write to a sixth, never back into the first five. The model is written as code with a checker in [`research/datamodel/`](../research/datamodel/), and four datasets have been loaded through it.

| Table | One row is | Main fields |
| --- | --- | --- |
| person | One participant, under a study pseudonym | cohort, terms of use |
| source | Whatever produced a record: a device, a lab, an app, the person, a simulator | what it is, trust grade, body site |
| observation | One value of one stream over one interval | person, stream, start, end, value, unit, source, kind, method, quality, time basis |
| event | Something that happened or was done: a meal, an exercise bout, a seizure, a clinic visit | person, type, start, end, source, kind, attributes |
| coverage | A period when a stream or an event log was being recorded | person, stream or log, source, start, end, state |
| estimate | What a model said | person, target, time, mean, spread, model version, inputs used, abstained |

Three rules are enforced by the checker:

1. **Measured, reported, derived and simulated are different kinds** and are never mixed. A vendor's nightly summary is derived, not measured.
2. **Missing is not zero and not "nothing happened".** Only a coverage row says a stream was being recorded. Outside coverage the state is unknown. This matters most for rare events such as seizures.
3. **Every record names its source, and every source has a trust grade:** reference, clinical, consumer, self-report or simulated.

Units follow one vocabulary of 38 streams, each with a canonical unit and a plausible range. Each timestamp carries a time basis: true clock, local, date-shifted, relative or simulated.

### What loading four datasets showed

| Dataset | People | Observations | Kinds | Events |
| --- | --- | --- | --- | --- |
| CGMacros | 45 | 2,580,115 | 1.93 million measured, 0.65 million derived, 90 reported | 1,706 meals |
| LifeSnaps | 71 | 61,457 | 45,427 derived, 16,030 reported | none |
| NHANES 2011 to 2014 | 11,329 | 594,154 | 560,739 measured, 22,658 reported, 10,757 derived | none |
| Pulse volunteers | 40 | 89,960 | all simulated | 80 exercise bouts |

- **The model held all four** without a dataset-specific column: minute-level sensors, daily vendor summaries, one-visit lab panels and a simulator.
- **The checker found real problems.** 458,288 NHANES lab values load without a unit, because 46 lab tests are not yet in the vocabulary. Nineteen values fall outside plausible ranges, including 13 diastolic pressures below 30.
- **None of the four has a true clock.** Three are local or date-shifted and one is a single undated visit. The time-basis field is needed, not optional. None gives a quality value with any reading either.
- **LifeSnaps holds no measured values at all** in this sense: every sensor number is a vendor summary. That is a fact about what consumer exports give, and the data model makes it visible.

Not in v1 yet: raw waveforms, which will be stored as files with a pointer row; consent scope finer than a cohort's terms of use, which waits for the Phase 1 consent form; and the harness writing its forecasts into the estimate table.

## Architecture v1

The architecture has five layers. Data moves up, and only the growth harness may change what layers 3 and 4 contain.

```mermaid
flowchart BT
  L1["1. Measurement and provenance: data model v1"] --> L2["2. Calibration"]
  L2 --> L3["3. Picture of the person"]
  L3 --> L4["4. Narrow forecasts, each with its own exam"]
  L4 --> L5["5. Explanation"]
  H["Growth harness"] --> L3
  H --> L4
```

Layer 3 is the holistic part: one picture of the person that every forecast shares. Each forecast in layer 4 stays narrow and is released only after its own exam.

| Layer | What it holds now | Status |
| --- | --- | --- |
| 1. Measurement and provenance | Data model v1 | Decided |
| 2. Calibration | A map from each device's reading to a common scale, with a personal offset; heart rate variability on a log scale | Designed. Its numbers need clinic-grade reference data |
| 3. Picture of the person | Traits on paper. A personal level for every stream and response, with traits shared across body systems. The stream's recent past and the state before a load. How predictable this person is | First four confirmed; shared traits an early sign |
| 3, not yet earned | Personal strength of response, state-dependent response, links between daily streams, slow drift | Offered and turned down, or untested |
| 4. Narrow forecasts | Tonight's sleeping heart rate and variability. Response to a meal. Next: response to a standard load, then a rare-event risk | Two running on public data |
| 5. Explanation | A language model that words observations, forecasts and uncertainty. It never invents a measurement and never produces the forecast | Decided, not built |

A forecast is put together the same way everywhere:

- **Mean** = the population average, plus shared terms (state before, traits, the load, the stream's own past, the day's actions), plus the person's level.
- **Spread** = a base spread per response, widened or narrowed by who the person is.
- **Learning runs at two speeds.** A person's level updates with every new event. Shared weights change only in a release that has passed the exams.
- **A missing input** falls back to the person's own average. Widening the spread when inputs are missing is designed and not yet built.

The model class is deliberately plain: additive shared terms and a personal level. Boosted trees with no structure scored lower on every exam so far. A deep network becomes a candidate when a real dataset is large enough for a free-form model to win an exam.

## How the architecture is allowed to change

No part of layers 3 and 4 changes by argument. A change goes through the growth harness in a fixed order:

1. **A hypothesis.** The critic finds predictable structure in the errors, or a person proposes what the model lacks.
2. **A prediction, committed first.** Whether the new piece will be kept, and where, is written to the repository before any run.
3. **A known-answer test.** The piece is tried in invented worlds of the same size as the real dataset. It must be found where planted and stay out where not.
4. **Real runs.** Six runs, each hiding a different quarter of the people. A piece counts only if it is kept in at least four.
5. **One exam.** Held-out days and held-out people, used once.
6. **The record.** The outcome goes into the memory, failures included.

| Standing | Rule | Pieces now |
| --- | --- | --- |
| Confirmed | Kept on two independent real datasets, with an exam gain for new people | Personal level |
| Confirmed on one dataset | Kept on one real dataset with an exam gain | State before a load, traits on paper, a stream's own past, the day's actions, the load |
| On probation | Kept by the rules, but the exam gain for new people was not positive | Free-form remainder, spread by traits |
| Not supported | Offered on real data and turned down | Personal strength of response, state-dependent response, links between daily streams, spread by load |

A forecast in layer 4 has its own release gate, separate from the standing of its pieces:

- It beats a named simple baseline on a proper score, on held-out time and on held-out people, reported separately.
- Its 80% intervals hold between 75% and 85% of held-out cases.
- It is also scored on every eligible case, so a sensor that is often not worn cannot look better by skipping hard cases.
- Unknown is never counted as "no event".
- Nothing reaches a person or a clinician without a separate prospective study and ethics review. A good offline score does not authorise alerts.

## What the research handoff contributed

The handoff of 5 December 2026 was written from the 29 November snapshot. Seven of its points are now part of this design, and three were not adopted as written.

| Taken from the handoff | Where it sits now |
| --- | --- |
| One measurement and provenance layer; measured, reported and inferred kept apart; source, time, unit, quality and missingness kept | Data model v1 and its three rules |
| Many narrow, falsifiable models instead of one opaque holistic score | Layer 4, and the definition of "holistic" as a shared picture of the person |
| A language model must not invent measurements, infer causes or produce the risk score | Layer 5 |
| Unknown is not negative; score on all eligible cases; report new people separately; guard against leakage | The coverage table and the release gate |
| A decision log that separates observed, reported, hypothesis and decision | The decision log below |
| A sensor-by-sensor test of seizure forecasting on the public My Seizure Gauge data, starting with a one-participant feasibility audit and fixed stop or go criteria | First item of the next experiments |
| A sensor stays provisional until its benefit repeats and is worth its cost, power and wear burden | The hardware line in the decision log |

| Not adopted as written | Why |
| --- | --- |
| Making next-day seizure risk the single first research question | It narrows the project to one condition. It is kept as the first clinical forecast to attempt, and the choice is the founder's and the clinician's |
| Its statement that links across signals add no value | True for daily streams on LifeSnaps. Since then CGMacros showed an early sign of a trait shared by glucose and heart responses |
| Device studies A to E and the 12-week observatory as near-term work | They need devices and volunteers. They wait for the pilot talks |

One detail to settle in the audit: the Zenodo page describes 11 participants and emphasises heart rate and steps, but lists eight participant archives. The handoff's spot check found raw pulse, motion, skin conductance and temperature files in one of them.

## Next experiments on public data and simulation

Six experiments can run now with no volunteers. They are ordered by how much each settles per megabyte and hour. The first four need a download to be approved.

| Order | Experiment | Data | What it settles |
| --- | --- | --- | --- |
| 1 | Responses in real people | [Treadmill maximal exercise tests](https://physionet.org/content/treadmill-exercise-cardioresp/1.0.1/), University of Málaga. 992 tests from 857 people, heart rate and oxygen use breath by breath. 6.3 MB | Whether the early, easy part of a graded load reveals fitness beyond age, height and weight. This is Simulation 1 in real people, with the hidden trait Pulse lacked. Repeat tests show whether a person's response is stable |
| 2 | One person, several kinds of load | [Wearable device dataset from induced stress and structured exercise](https://physionet.org/content/wearable-device-dataset/1.0.1/Wearable_Dataset/). 36 people, wrist pulse, motion, skin conductance and temperature at full rate. 69.7 MB | Whether responses to mental stress, steady exercise and sprints share a personal trait: the holism test. Which raw channels earn their place |
| 3 | Seizure data feasibility audit | [My Seizure Gauge](https://zenodo.org/records/17380899), one participant archive of 3.3 GB plus the 1.3 kB seizure-times file. CC BY 4.0 | Whether seizure times can be matched to the wearable clock, and how much jointly recorded time exists. Stop or go for a forecasting pilot, decided before any performance is looked at |
| 4 | A second meal world | [BIG IDEAs Lab glycemic variability and wearable data](https://www.physionet.org/content/big-ideas-glycemic-wearable/). 16 people, glucose sensor plus raw wrist signals, a standard breakfast every other day. 4.7 GB | Whether the meal model from CGMacros carries over to new people and a new device, and whether the memory helps in the move |
| 5 | Pulse with about 20 loads per volunteer | Simulation, about two hours of computing | A known-answer event world large enough to test personal strength of response |
| 6 | Upkeep | None | Intervals that are too wide; units for the 46 lab tests; the harness reading from the store and writing estimates |

The single available volunteer is not needed for any of these. A two-week daily standard load with his own phone or watch remains the cheapest first real recording once the pilot talks allow it.

Datasets that need an application and are worth starting when convenient: AI-READI (over 1,000 people with glucose sensors, watches and clinic values) and SeizeIT2 (wearable recordings with labelled seizures).

## Round 1 results

5 December 2026. Specs and predictions for this round were committed before any of the data was opened: [`research/specs/EXPERIMENTS_ROUND1.md`](../research/specs/EXPERIMENTS_ROUND1.md). All four experiments and one harness round are done. Where this section and earlier tables disagree, this section is current.

| Work | Verdict | What it changes | Details |
| --- | --- | --- | --- |
| Experiment 4: a light load and fitness, 709 adults | A small gain (+0.047 skill, interval 0.019 to 0.074), at the edge of the bar set in advance | Heart rate under a fixed light load enters the picture of the person as a stable level (repeats 0.78). "A load is worth a sensor" stays confirmed in simulation only | [`research/exp4_treadmill`](../research/exp4_treadmill/README.md) |
| Experiment 5: three kinds of load on the wrist, 36 adults | Could not be answered: the wristband detected beats in about 10% of exercise time | Phase 1 reads the response in a still recovery after the load, with a chest strap as reference | [`research/exp5_loads`](../research/exp5_loads/README.md) |
| Experiment 6: seizure data audit, 8 participants listed, 1 read in full | Counts pass (185 covered days, 17 eligible lead seizures); the seizure-time clock is not documented in the release, so not a go yet | Seizure risk is a realistic first clinical forecast on public data once one question about the clock is answered | [`research/exp6_seizure_audit`](../research/exp6_seizure_audit/README.md) |
| Experiment 7: second meal world, 15 adults | For an identical breakfast the person is 0.62 of the variance in glucose rise (interval 0.10 to 0.83); for free meals 0.05 | The clearest support so far for the working hypothesis. State before the meal and the meal are confirmed on a second dataset | [`research/exp7_meals2`](../research/exp7_meals2/README.md) |
| Harness round 3: error shape and noise floor | Heavy-tails hypothesis refuted on the first meal dataset (grown in 1 of 6 runs); noise floor rule adopted | Person-level pieces pay a measured floor more than ten times the rent. Intervals there are too wide because responses become less variable later in the study | [`research/harness`](../research/harness/README.md) |

**Predictions.** Twenty-four were judged this round and ten held. The record before this round was 11 of 14. All are in [`research/harness/memory.json`](../research/harness/memory.json).

**Standings after this round.**

| Part of the picture | Standing | Evidence |
| --- | --- | --- |
| State before a meal, and the meal itself, in the meal model | Confirmed | Grown on both meal datasets |
| A person's own response to an identical load | Confirmed on one dataset | Standard breakfast: 0.62 of the variance in glucose rise lies between people (interval 0.10 to 0.83), against 0.05 for free meals |
| Heart rate under a fixed light load, as a personal level | Confirmed on one dataset | Repeats 0.78 between a person's tests |
| Links between body systems under one load | Confirmed on one dataset | The heart's response adds 0.19 skill for the breathing response beyond the questionnaire; absent in Pulse |
| Personal level in the meal model | Confirmed on one dataset | 6 of 6 runs on the first meal dataset, 3 of 6 on the second |
| Questionnaire traits in the meal model | Confirmed on one dataset | Clear the person-level noise floor in 5 of 6 runs on the first dataset; 2 of 6 on the second, which has two traits |
| A short load reveals hidden capacity | On probation | Strong in simulation; +0.047 skill for fitness in real people |
| Heavy-tailed errors | On probation | 1 of 6 runs on the first meal dataset, 4 of 6 on the second, where the piece is grown wrongly in one invented run in nine |
| Personal strength of response (slope, timing) | Not supported | Repeats 0.46 and 0.38 between tests, against 0.78 for the level; no personal slopes in three earlier datasets |
| Traits shared across kinds of load | Untested | The one dataset that could test it has no usable heart signal during exercise |

**The harness now improves by a fixed loop** (`research/harness/improve.py`): diagnose, propose, predict, check on invented worlds, run, record. It follows "Regularized Recursive Self-Improvement" (arXiv 2609.24972) for how a change is accepted and "Self-Improvement Memory Enables Continual Recursive Self-Improvement" (arXiv 2611.18856) for what is remembered. Open proposals after round 3: let the spread follow time in study; require a gain on two halves of the selection events; test carry-over again (it was grown in 0 of 6 runs on the second meal dataset).

**Next.**

1. Settle the seizure clock: the release points to a describing article (Epilepsia, DOI 10.1111/epi.18466). If it documents the seizure files and the clock alignment, the audit becomes a go; otherwise ask the dataset's authors.
2. Decide the first clinical forecast. If it is seizure risk, write the pilot spec: chronological, per person, sensor by sensor, predictions first.
3. Harness round 4 on the two open proposals.
4. Find a dataset with a chest ECG during exercise (candidates to check: PPG-DaLiA, WESAD).
5. Pulse with about twenty loads per volunteer.
6. Phase 1 protocol: keep each daily load identical from day to day and end it with a fixed still recovery.

## Decision log

Each line is one of four classes: a decision, something observed in our own runs, something reported by others and not reproduced here, or a hypothesis. A later entry that contradicts an earlier one names it instead of rewriting it. Decisions without a named owner were taken in drafting this document and stand until the founder changes them.

| Date | Class | Statement | Basis |
| --- | --- | --- | --- |
| 5 Dec 2026 | Decision | Work continues on public data and simulation until the pilot study is agreed | Founder |
| 5 Dec 2026 | Decision | Data model v1 is fixed: five input tables, one output table, three rules | Four datasets loaded and checked |
| 5 Dec 2026 | Decision | "Holistic" means a shared picture of the person feeding narrow forecasts. No single score | Harness v0 and v1; research handoff |
| 5 Dec 2026 | Decision | The model class stays structured until a free-form model wins an exam on real data | Free-form lost on every exam so far |
| 5 Dec 2026 | Decision | Own hardware must give a true clock and a quality value with every reading | See next line |
| 5 Dec 2026 | Observed | None of 3.3 million public observations carries a quality value, and no dataset has a true clock | Data model v1 coverage report |
| 5 Dec 2026 | Reported, not reproduced | The My Seizure Gauge archives hold raw wrist signals beyond heart rate and steps | Handoff spot check of one archive |
| 4 Dec 2026 | Observed | Meal responses are forecast from the state before the meal, traits on paper, a personal level and the meal | Harness v1 on CGMacros, six runs |
| 4 Dec 2026 | Observed | One trait shared by glucose and heart responses is worth about half a personal level | Same runs; 44 people |
| 4 Dec 2026 | Observed | A memory of past attempts used as a prior did not clearly help on small data | 48 runs in invented worlds |
| 4 Dec 2026 | Decision | Every new piece gets a prediction committed before its run | Self-Improvement Memory paper; 11 of 14 predictions held |
| 30 Nov 2026 | Observed, simulation only | A short easy load reveals body size and metabolism that resting signals do not | Pulse, 40 virtual adults |
| 29 Nov 2026 | Observed | Nightly streams from one watch carry short memories and no links to each other | Harness v0 on LifeSnaps, six runs |
| 29 Nov 2026 | Observed | Wrist motion adds almost nothing to explaining lab values between people | NHANES, 8,192 adults |
| 29 Nov 2026 | Hypothesis | The holistic part of a person lives in responses to known loads and in links between those responses | One early sign on CGMacros; experiments 1 and 2 test it |
| 29 Nov 2026 | Hypothesis | A short standard protocol can be worth as much as an extra sensor | Simulation only so far |
| 29 Nov 2026 | Hypothesis | Slow drift in a person's levels carries their health trajectory | Untested; needs records longer than three months |
| Open | Decision needed | Which clinical forecast is attempted first. Candidate: seizure risk, on public data | Founder and clinician |

## Limits

- **No data from India.** Every dataset used so far comes from the United States or Europe. Nothing here shows the design holds for the people the hardware is meant for first.
- **No volunteers of our own, no clinic-grade reference, nobody followed past three months.** Calibration and slow drift are designed and untested.
- **Small real datasets.** The event model rests on 44 people over ten days. Personal strength of response may exist and be invisible at that size.
- **Vendor summaries and simulators.** LifeSnaps values are a watch maker's summaries, and Pulse's people are built from a few numbers.
- **One model family.** The harness finds only pieces someone has written, inside an additive family. A better architecture outside that family would not be found by it.
- **Data model v1 is untested on raw waveforms and on rare events.** The seizure audit is its first test on both.

## Sources

- [WORLD_MODEL_DESIGN_V0.md](WORLD_MODEL_DESIGN_V0.md), with every experiment in full
- [My Seizure Gauge long-term wearable data](https://zenodo.org/records/17380899)
- [Treadmill maximal exercise tests, University of Málaga](https://physionet.org/content/treadmill-exercise-cardioresp/1.0.1/)
- [Wearable device dataset from induced stress and structured exercise sessions](https://physionet.org/content/wearable-device-dataset/1.0.1/Wearable_Dataset/)
- [BIG IDEAs Lab glycemic variability and wearable device data](https://www.physionet.org/content/big-ideas-glycemic-wearable/)
- [Self-Improvement Memory Enables Continual Recursive Self-Improvement](https://arxiv.org/abs/2611.18856)
- [RRSI: Regularized Recursive Self-Improvement of Agent Harnesses](https://arxiv.org/abs/2609.24972)
