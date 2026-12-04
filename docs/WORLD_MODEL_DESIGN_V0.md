# Personal health world model: design v0

29 November 2026 · Desmic (Kumar Shashank) · Labs on the Wrist research

> Research design draft. Not a medical device and not medical advice. Simulation numbers come from an invented world.
>
> Live version with comments: [Claude doc](https://claude.ai/artifact/Wd7oM7vUaiCMYykqeqD4K8) · Companion: [Phase 1 protocol](PHASE1_PROTOCOL.md)

The proposal is a model that holds a person's hidden health state, predicts how it moves given what they do, and learns at two speeds: daily per person, and in validated releases for everyone.

## At a glance

```mermaid
flowchart TB
  M["Measurements, any subset<br/>phone, watch, reference devices, clinic, self-report"]
  E["Encoders and calibration<br/>features, quality score, device correction, trust tier"]
  S["Hidden state and dynamics<br/>holds the state and how sure it is<br/>predicts the next state given the action<br/>runs at several timescales<br/>works with whatever inputs are present"]
  R["Readouts<br/>forecasts, change alerts, estimates of clinic measures"]
  L["Language interface<br/>explains state and uncertainty; never invents numbers"]
  A["Actions and events<br/>sleep, meals, medication"]
  T["Two-speed learning<br/>personal daily, shared slow"]
  M --> E --> S --> R --> L
  A --> S
  T --> S
```

Measurements flow down into a hidden state that actions push around; answers are read out of that state, and a language model only explains them.

## What exists

Six recent systems cover parts of this idea, and none combines dense daily data, logged actions, clinical calibration and low cost.

| System | What it models | Data behind it | What it lacks for us |
| --- | --- | --- | --- |
| [HealthFormer](https://arxiv.org/pdf/2604.27899) (2026) | A person's trajectory across 667 measurements in seven domains; simulates interventions | About 15,000 deeply phenotyped people, visits about two years apart | Works on discretised summaries, so continuous daily dynamics are missing; its authors say it is not yet a clinical digital twin |
| [SensorWM](https://arxiv.org/pdf/2611.08568) (Nov 2026) | Weekly wearable features, predicted forward given steps, sleep and cardio minutes | About 97,000 Fitbit users, 12-week windows | Weekly resolution, three actions only, observational; authors call its counterfactuals associations, not causal effects |
| [Multimodal EEG world model](https://www.medrxiv.org/content/10.64898/2026.07.20.26358450v1.full) (2026) | Next brain-signal state, conditioned on heart, muscle and movement | Wearable EEG recordings from people with epilepsy | No actions; seconds-scale only; needs EEG |
| [Apple WBM](https://arxiv.org/pdf/2507.00191) (2025) | Behaviour summaries from watch and phone, for 57 health tasks | 2.5 billion hours, over 160,000 people | A predictor, not a simulator; Apple devices only; closed |
| [Google SensorLM](https://arxiv.org/pdf/2506.09108) (2025) | Links sensor data to natural language | 59.7 million hours, over 103,000 people | Describes signals; does not model state or actions |
| [Delphi-2M](https://www.nature.com/articles/s41586-025-09529-3) (2025) | Rates of over 1,000 diseases from past diagnoses | 400,000 UK Biobank records, tested on 1.9 million Danish | Diagnosis codes only, no physiology |

A 2026 perspective, [Rethinking World Models for Biosignals](https://arxiv.org/pdf/2610.17510), names why this is hard. Forecasting well does not show a model can simulate an intervention. For that it needs a real, selectable action and evidence that it captures the action's effect. Three properties of bodies get in the way:

- **Delay:** the gap between an action and its effect varies by person and occasion.
- **Openness:** other drivers, often unrecorded, shape the same signal.
- **Its own motion:** the body keeps changing without any action, and its state before an action shapes the response.

Phase 1 already answers part of this. The daily stand test and weekly step test are real, selectable actions with known timing, repeated on the same person.

## What the model must do

Seven requirements follow from the project's aims, and each one rules out a class of designs.

1. **Work with any subset of measurements.** A person with only a phone and a person with a full kit use the same model, with wider uncertainty for the first.
2. **Be conditioned on actions.** Sleep, meals, exercise, medication and illness are inputs, not noise.
3. **Run at several timescales.** Reflexes take seconds, recovery takes days, cycles take weeks, fitness and ageing take months.
4. **Say how sure it is, and abstain.** Every estimate carries uncertainty, and "cannot tell from this" is a normal answer.
5. **Learn at two speeds.** A personal layer adapts daily; the shared layer changes only in validated, versioned releases.
6. **Respect trust tiers.** Clinician-confirmed and medical-grade data can be training targets. Lower tiers are inputs with a learned noise level.
7. **Keep the person's own words as data.** Self-report is the main sensor for mind and experience, and it is never overwritten by an inference.

## Architecture v0

Each component starts as the simplest thing that works on a few people, with a named upgrade once data justifies it. A language model sits only at the end, as the interface.

| Component | Job | Simple start | Later upgrade |
| --- | --- | --- | --- |
| Signal encoders | Turn each raw stream into features with a quality score | Hand-built features (resting heart rate, variability, recovery slope, sleep timing) plus open PaPaGei embeddings for PPG | Encoders fine-tuned on our calibrated data |
| Calibration layer | Put each device's reading on a common scale with a known error | A per-device correction from the clinic days | Corrections that depend on motion, skin tone and temperature |
| State estimator | Hold the hidden state and its uncertainty from any subset of inputs | A linear state-space model with a Kalman filter per person, which handles missing inputs natively | A learned latent state, trained with inputs masked at random |
| Dynamics | Predict the next state given the action | Linear, action-conditioned, one step per day | State-dependent action effects, delays, several timescales |
| Personal layer | Fit the shared model to one person | Personal baseline and offsets, shrunk toward the shared model | A small per-person adapter trained on the device |
| Readouts | Turn the state into answers | Regression heads with intervals: next-day forecast, change alert, estimate of a clinic measure | Calibrated probabilistic heads with an abstention rule |
| Language interface | Explain the state, its uncertainty and what changed | Templated summaries | A language model that reads model outputs and records, and never invents numbers |

Two choices are deliberate. The first model is linear because a few people over 12 weeks cannot support more, and a linear state-space model is already a small world model. Later versions should predict the next state in the model's own latent space, as SensorWM and the EEG world model do, because raw wearable signals are mostly noise.

## Open choices

Eight architecture questions are undecided, and each has an experiment that can settle it, most of them before any volunteer is enrolled.

| Open choice | Options | Experiment that settles it | Where it can run |
| --- | --- | --- | --- |
| Shared or personal | Shared model, personal model, or shared-then-personal | Learning curves: skill against days of data per person | Simulation 0 (first pass below), LifeSnaps, then Phase 1 |
| How many state axes | A fixed small number, or learned | Count axes with held-out data and check the count is stable across resamples and cohorts | Simulation, NHANES, AI-READI, then Phase 1 |
| Time step | One daily step, or layers for seconds, hours, days and weeks | Forecast skill at each horizon; does a slow layer add skill beyond two weeks? | Simulation, LifeSnaps |
| Which actions, and their delays | Sleep, meals, exercise, medication, illness; fixed or learned delay | Fit with and without each action on matched histories; test whether the response depends on the state before it | CGMacros (meals), VitalDB (drugs), Phase 1 challenge tests |
| Missing inputs | A model per kit, or one model trained with inputs masked | Remove streams at test time and plot how gracefully skill falls | Simulation, AI-READI, Phase 1 |
| Prediction target | Raw signals, or the model's own latent state | Same data and encoder, compared on downstream tasks and on robustness to sensor noise | Public PPG data, simulation |
| Physiology built in | Purely learned, or known physiology as structure | Train on a mechanistic simulator where the truth is known; test recovery, then transfer to real data | Pulse engine, The Virtual Brain |
| Uncertainty method | Filter covariance, ensembles, or conformal intervals | Coverage: do 90% intervals contain the truth 90% of the time, including on shifted data? | Every dataset |

After Phase 1 starts, two experiments need people and cannot be simulated:

- **Alternating weeks.** One person changes one thing on a pre-set schedule, for example a daily evening walk, and the model must predict the difference. This is the cleanest interventional data a small team can produce.
- **Predict the clinic day.** Before each calibration day, the model writes down its estimate of every clinic measurement. The clinic then marks the exam.

## What we can do right away

Six public datasets and two open simulators are enough to test most of the open choices before volunteers or a clinic are available. Check each licence before any commercial use.

| Resource | Access today | What it holds | Question it answers for us |
| --- | --- | --- | --- |
| [NHANES 2011-2014](https://www.physionet.org/content/minute-level-step-count-nhanes/1.0.2/) | Public, no application | 14,693 people with a week of 80 Hz wrist motion, plus lab tests and examinations | Between people: which labs are partly visible from motion, and how many axes separate people |
| [LifeSnaps](https://zenodo.org/record/6826682) | Zenodo, open access, CC BY 4.0, 615 MB | 71 people, over 4 months, Fitbit Sense data with surveys and mood check-ins | Within a person: learning curves, shared against personal, self-report as data |
| [CGMacros](https://physionet.org/content/cgmacros/1.0.0) | Open on PhysioNet; non-commercial share-alike licence | 45 people, 10 days, two glucose sensors, meals of known composition, Fitbit | Action and response: a logged action with a measured effect and delay |
| [VitalDB](https://physionet.org/content/vitaldb/1.0.0/) | Open, no agreement | 6,388 surgeries with high-resolution vital signs, drugs given and lab results | Action-conditioned dynamics at fine time resolution |
| [AI-READI](https://fairhub.io/datasets/2) | Public part under a licence; use limited to type 2 diabetes research | Over 1,000 people with a Garmin watch, glucose sensor, ECG, retinal imaging and labs | Any-subset inputs and cross-type collapse, if our use fits its terms |
| [SeizeIT2](https://openneuro.org/datasets/ds005873) | Open on OpenNeuro | 125 people with epilepsy; behind-ear EEG, ECG, muscle and motion, seizures labelled | The brain layer: what non-EEG signals carry about seizure state |
| [Pulse Physiology Engine](https://pulse.kitware.com/) | Open source, Apache 2.0, Python interface | A whole-body simulator: heart, lungs, nerves, hormones, kidneys, drugs | Virtual volunteers with known truth, run through the Phase 1 protocol |
| [The Virtual Brain](https://docs.thevirtualbrain.org/tutorials/tutorial_3_ModelingEpilepsy.html) | Open source | Brain-network simulator with the Epileptor seizure model; 30 open virtual epilepsy patients on EBRAINS | Synthetic seizures with known parameters for the brain layer |

The order I would run them in:

1. **Extend Simulation 0** with delays, missing streams and responses that depend on the starting state. It costs nothing and tests the analysis code before real data arrives.
2. **CGMacros action exam.** Predict the glucose response to a logged meal, with and without the meal as an input, shared against personal. First pass done; results are in Exam 1 below.
3. **NHANES collapse map.** How much of each lab value is explained by demographics, then cheap examination measures, then wrist motion. First pass done; results are in Exam 2 below.
4. **LifeSnaps learning curves.** The real-data version of Simulation 0's second experiment. First pass done; results are in Exam 3 below.
5. **Virtual volunteers in Pulse.** Run the stand test and step test on simulated people and check that the state estimator recovers the parameters we set. First run done; results are in Simulation 1 below.

## Simulation 0

A first synthetic-body bench is running, and in its toy world 12 weeks reveals most but not all of the hidden structure, logged actions matter more than extra weeks, and a shared model should come before a personal one. Every number below comes from an invented world, so it tests designs and code, not physiology.

The synthetic person has four hidden axes that settle over about a day, four days, two weeks and 200 days. Three daily actions (sleep, exercise, illness onset) push them, and people respond differently. Fourteen noisy streams observe the axes at three noise levels. Code: [`research/sim0/sim0_synthetic_body.py`](../research/sim0/sim0_synthetic_body.py).

**Experiment 1: how many of the four true axes does the data reveal?**

| Data | Axes found, of 4 |
| --- | --- |
| Within a person, 14 days | 1.9 |
| Within a person, 28 days | 2.6 |
| Within a person, 84 days (Phase 1 length) | 3.5 |
| Within a person, 168 days | 3.8 |
| Within a person, 365 days | 4.0 |
| Between 300 people, one week each, calibrated devices | 3.8 |
| Between 300 people, one week each, personal offsets left in | 3.6 |

The axis that goes missing is the slow one: a follow-up run found it in roughly half of the 12-week datasets, while the three faster axes were found almost every time. Slow structure has to come from longer follow-up or from differences between people, which is one more reason to run the public cohorts in parallel.

**Experiment 2: next-day prediction skill on held-out days.** Zero means no better than the person's own average; one would be perfect. Eight people; the two blocks differ in how differently people respond to the same action.

| Days per person | People differ | Personal, no actions | Personal, with actions | Shared, with actions | Shared, then personal |
| --- | --- | --- | --- | --- | --- |
| 28 | a little | -0.41 | -0.16 | 0.25 | 0.11 |
| 84 | a little | 0.03 | 0.27 | 0.43 | 0.36 |
| 168 | a little | 0.21 | 0.43 | 0.50 | 0.47 |
| 365 | a little | 0.30 | 0.51 | 0.53 | 0.52 |
| 28 | a lot | -0.42 | -0.09 | 0.16 | 0.11 |
| 84 | a lot | 0.06 | 0.30 | 0.35 | 0.37 |
| 168 | a lot | 0.20 | 0.43 | 0.40 | 0.46 |
| 365 | a lot | 0.31 | 0.52 | 0.45 | 0.53 |

What this suggests for the design, to be re-tested on real data:

- **Log actions.** At 84 days, adding actions lifts a personal model from 0.03 to 0.27. That is more than doubling the study to 168 days without them (0.21).
- **Start shared.** With a month of data, a personal model is worse than the person's own average, and only the shared model helps.
- **Personalise later.** When people differ a lot, shared-then-personal is best from 84 days on, and its lead grows with time.
- **Do not expect slow axes from Phase 1 alone.**

## Letting the model choose the hardware

Yes: once the model can be trusted, a sensor's worth is the uncertainty it removes from the hidden state per rupee, and that can be worked out even for a sensor we have not built.

- **Rank what exists.** Run the model's filter with a subset of streams and measure how much of each state axis is still unknown. Add the stream that removes the most uncertainty per unit of cost, and repeat. The sequence is the cost frontier from the Phase 1 plan.
- **Price a sensor before building it.** Describe a hypothetical sensor by which axes it would see and how noisy it would be. The model returns how much uncertainty it would remove.
- **Weight by what matters.** Uncertainty on an axis counts only if a decision or a clinic exam depends on that axis.

A third experiment in Simulation 0 shows the method in the toy world. Costs are invented: 1 for a self-report question, 2 for a consumer stream, 10 for a reference device.

| Streams the model picked | Cost so far | Uncertainty left (1.00 = knows nothing) |
| --- | --- | --- |
| None | 0 | 1.00 |
| 2 self-report questions | 2 | 0.65 |
| Those, plus 2 consumer streams | 6 | 0.38 |
| Those, plus 4 more consumer streams | 14 | 0.26 |
| All 14 streams, including reference devices | 57 | 0.11 |

Asked to price one new sensor on top of the first four streams, the model valued a sensor for the medium axis most (0.38 to 0.32) and one for the slow axis least (0.38 to 0.36).

Two cautions:

- **The ranking is only as good as the model.** It is meaningful only after the model passes the exams below.
- **Finding an axis and tracking it are different problems.** The slow axis was the hardest to discover in 12 weeks, yet the cheapest to track once known, because noise averages out over many days. Slow states need less sensor quality than fast ones.

## Exam 1: CGMacros, first pass

On 1,464 logged meals from 44 people, knowing the meal improved prediction of the glucose response, a personal baseline mattered more than any other single addition, and the watch added almost nothing for this target.

The target is the mean glucose rise over the two hours after a meal (average 20.8 mg/dL, standard deviation 28.8). Meal contents are the participants' own estimates. Code and full numbers: [`research/exam1_cgmacros/`](../research/exam1_cgmacros/).

**Does the action help?** For a person the model has never seen, adding the logged meal to the pre-meal glucose state raised R² from 0.12 to 0.20. The correlation between predicted and actual rise inside each person went from 0.31 to 0.47.

**Shared or personal?** Each person's first 60% of meals (about 20) were available to learn from; the rest were the exam. Skill of zero means no better than that person's own average rise.

| Model | Skill on 605 exam meals |
| --- | --- |
| Shared model, nothing personal | 0.02 |
| Shared model plus a personal offset | 0.24 |
| Shared model plus the person's running glucose baseline | 0.35 |
| The same, with a personal slope | 0.41 |
| Fully personal model | 0.41 |

A shared model given a personal baseline matched a fully personal one, and the baseline needs no labelled meals, only wearing the sensor. Real data also corrected the toy world: a personal model was competitive after about 20 meals, so people differ in this response more than Simulation 0 assumed.

**What is each data source worth?** For a new person:

| Data used | R² | Correlation inside each person |
| --- | --- | --- |
| Watch only | 0.01 | 0.20 |
| Meal log only | 0.13 | 0.42 |
| Meal log + watch | 0.13 | 0.43 |
| Meal log + one clinic visit | 0.17 | 0.42 |
| Meal log + glucose sensor before the meal | 0.20 | 0.47 |
| Everything | 0.32 | 0.59 |

This is the hardware question answered on real data for one target: for glucose response the watch is worth little, and the sources are worth more together than apart.

Three more findings:

- **The response depends on the starting state.** Letting inputs interact raised R² from 0.32 to 0.37.
- **Delay varies by occasion more than by person.** Glucose peaked a median 57 minutes after a meal (middle half 36 to 92). The spread within one person was 32 minutes, against 15 between people.
- **Two sensors agree on change far better than on level.** The two glucose sensors on the same person differed by 35 mg/dL on average. After removing each person's constant offset the gap was 13, and their meal rises differed by 11. Neither sensor is ground truth here.

Limits: one dataset from the United States, ten days per person, self-estimated meals, and a non-commercial licence.

## Exam 2: NHANES collapse map, first pass

Across 8,192 adults, a week of wrist motion added little to any of 53 lab values beyond age, sex and body measurements, and the routine panel collapsed to roughly 20 independent dimensions, not a handful.

Each number is the share of a lab's variation explained on held-out people (R²). The steps add information in order of cost: demographics, then a scale, tape measure and blood-pressure cuff, then a week of hourly wrist-motion summaries. Code and the full 53-lab table: [`research/exam2_nhanes/`](../research/exam2_nhanes/).

| Lab value | Demographics | + scale, tape, cuff | + wrist motion |
| --- | --- | --- | --- |
| Fasting insulin | -0.02 | 0.32 | 0.34 |
| HDL cholesterol | 0.10 | 0.24 | 0.25 |
| HbA1c | 0.11 | 0.20 | 0.20 |
| Fasting triglycerides | 0.06 | 0.18 | 0.18 |
| White cells | 0.02 | 0.12 | 0.12 |
| Albumin | 0.18 | 0.25 | 0.27 |
| Vitamin D | 0.19 | 0.21 | 0.23 |
| Creatine kinase | 0.27 | 0.28 | 0.31 |
| Haemoglobin | 0.38 | 0.40 | 0.40 |
| Potassium | 0.06 | 0.05 | 0.05 |

What it says:

- **Motion adds little between people.** The largest gain from motion on top of the other two steps was 0.03, for creatine kinase. Run-to-run noise is about 0.01 to 0.02, so most gains are indistinguishable from zero.
- **Cheap examination measures add far more.** A scale, tape and cuff took fasting insulin from nothing to 0.32 and HDL from 0.10 to 0.24. They belong on the measurement ladder as their own rung, below any watch.
- **The number of labs collapses only partly.** Of 46 routine labs, 15 are almost fully predictable from the others, mostly through arithmetic links such as haemoglobin and haematocrit. But 18 are less than half predictable, and it takes 20 components to hold 80% of the panel's variation.

This is the hardest setting for the idea, not a verdict on it: differences between people, levels not responses, motion without any pulse signal, hourly summaries, and one week. It says where not to look first. Within-person change, responses to challenges and pulse signals are the settings the earlier hypotheses bet on, and they need Phase 1 or the other public datasets.

## Exam 3: LifeSnaps within-person test, first pass

Inside one person, a consumer watch's daily summaries move in about three independent directions. A shared model with a personal baseline predicts tonight's sleeping heart rate and heart rate variability modestly, and the watch does not know how the person says they feel.

[LifeSnaps](https://zenodo.org/records/7229547) followed 71 volunteers wearing a Fitbit Sense for two to three months each, with mood check-ins on the phone. This exam uses Fitbit's daily summaries: 4,708 person-days, of which about 2,440 nights have sleeping heart rate and heart rate variability. Exam 2 compared people with each other; this one follows each person over time. Code and full results: [`research/exam3_lifesnaps/`](../research/exam3_lifesnaps/).

The first table separates who a person is from how their day went. The second column is the share of a stream's variation that lies between people. The last three ask how well the average of a person's first days matches their average after day 28, as a correlation across people.

| Stream | Share between people | First day | First 7 days | First 28 days |
| --- | --- | --- | --- | --- |
| Heart rate variability, asleep | 0.76 | 0.87 | 0.93 | 0.96 |
| Heart rate, asleep | 0.66 | 0.80 | 0.89 | 0.92 |
| Skin temperature, asleep | 0.53 | 0.61 | 0.83 | 0.91 |
| Steps | 0.31 | 0.48 | 0.73 | 0.87 |
| Minutes asleep | 0.26 | 0.46 | 0.75 | 0.88 |

The second table is the forecast. The model sees last night and today, and predicts tonight. It learns on the first 60% of each person's nights and is examined on the last 40%. Skill is the share of error removed compared with predicting the person's own average; 0 is no better than the average. Ranges are 95% intervals from resampling people.

| Predicting tonight's | From last night | + today's motion | + today's daytime heart rate | Personal model alone |
| --- | --- | --- | --- | --- |
| Heart rate, asleep | 0.17 | 0.19 | 0.22 (0.14 to 0.30) | 0.10 |
| Heart rate variability | 0.14 | 0.15 | 0.17 (0.06 to 0.25) | 0.12 |
| Breathing rate | 0.04 | 0.04 | 0.04 | -0.04 |
| Skin temperature | 0.04 | 0.04 | 0.04 | -0.07 |
| Minutes asleep | 0.00 | 0.01 | 0.01 | -0.06 |

Fitbit's resting heart rate is left out as a target because Fitbit smooths it across days: repeating yesterday's value already scores 0.77.

What it says:

- **Three directions, found slowly.** Across 12 streams on 2,223 complete days from 36 people, day-to-day change has three directions that stand above chance: how active the day was (29% of the variation), heart rate and its variability during sleep (22%), and how long the person slept (13%). In one person's data alone the count was 1.5 after 14 days, 2.2 after 28 and 2.6 after 56. Simulation 0 showed the same slow climb.
- **A personal baseline arrives fast for heart measures.** For a new person, the error in predicting sleeping heart rate fell from 9.4 beats per minute with the population average to 5.8 with their own first week, and to 4.9 with the shared model on top. Three more weeks brought it only to 4.8. Sleep length and steps need two to four weeks.
- **Shared dynamics beat personal dynamics at this length.** A model fitted to one person's first 28 days alone reached 5.3 beats per minute, worse than the shared model with a one-week baseline. This matches Simulation 0 and differs from Exam 1, where each person supplied dozens of meals with a strong, fast response. Baselines personalise in days. Slopes need months, or designed challenges.
- **What the body did today matters more than how much it moved.** Steps and activity minutes added little to the forecast. Daytime heart rate, taken from 09:00 to 21:00 so that no sleeping hour leaks in, added more. Shuffling each person's daytime streams across days removed the effect, as it should.
- **Motion cannot stand in for a pulse sensor.** From motion and sleep length alone, day-to-day change in sleeping heart rate was 0.03 predictable and heart rate variability 0.01. Adding heart rate recovered 0.41 of the change in variability, 0.50 on a log scale and 0.55 with a slope fitted per person.
- **Skin temperature stands apart.** It was 0.02 predictable from all other streams. Either it carries information nothing else has, or it is mostly noise. This dataset cannot tell which; the reference thermometer in Phase 1 can.
- **The watch does not know how the person feels.** Predicting whether someone reported feeling tired, rested, tense or happy that day, from the same day's and previous night's summaries, scored 0.51 to 0.56 where 0.50 is guessing. Adding mood to the forecast changed nothing. Self-report is its own stream and has to be asked for.
- **Response as a personal trait is not settled.** How strongly a person's night reacts to the day's load was only partly repeatable between odd and even days: correlations from 0.03 to 0.56 across eight pairings, in about 33 people. Everyday data is too uncontrolled to answer this. The standard daily load in Phase 1 is the proper test.

What changes in the design:

- The first dynamics model is shared, with a personal baseline per stream. Personal slopes are added only where months of data or designed challenges support them.
- The calibration layer works on a log scale for heart rate variability.
- Daytime heart rate enters as an input next to the logged actions.
- On hardware, a motion-only band is ruled out for tracking change within a person. A pulse sensor is the minimum, and skin temperature is the first extra sensor to validate.

Limits: these are Fitbit's processed summaries from one device, not raw signals. Only about half the days include night heart data, and people who wear a watch to bed may differ from those who do not. Mood comes from brief check-ins summarised per day. Nothing was randomised, so "adds to the forecast" does not mean "causes". The ceilings are low: about a fifth of night-to-night change was predictable at best. The rest is noise, unmeasured causes such as food, alcohol and illness, or signal that daily summaries discard.

## Growing the architecture: the harness

Nobody knows the right architecture for a whole-person model, and it may not exist yet. So the harness does not pick one. It starts from the emptiest model, adds one piece at a time, keeps a piece only if forecasts improve on data the loop did not fit, and stops when nothing predictable is left in the errors. In invented worlds with a known answer it found every planted mechanism and no others. On real nights it converged on a small model with no coupling between streams.

Code and results: [`research/harness/`](../research/harness/).

How one run works:

1. **Start empty.** Each person is their own average. Every stream is forecast one day ahead from the past and from what the person did.
2. **Offer every piece.** A piece is one small mechanism: a stream's own memory, coupling to other streams, an action, a delayed action, a response that depends on the current state, a curve, a weekly rhythm, personal slopes. There are 14 pieces in 8 families so far.
3. **Keep the best piece that pays.** Weights are fitted on the first half of each person's days. The piece is judged on the next quarter. It must add at least 0.002 of skill and stay ahead in 90% of resamples of people.
4. **Repeat, then prune.** When no piece pays, pairs are tried once. Then any piece whose removal costs nothing is removed.
5. **Call the critic.** A flexible model tries to predict the remaining errors from everything on the bench. Near zero means nothing visible is left. Above zero means a piece is missing and has to be invented.
6. **Sit the exam.** The last quarter of days, and a quarter of people the loop never saw, are used once.

The rules come from recent work on systems that improve themselves. [RRSI](https://arxiv.org/abs/2609.24972) (Google Research, September 2026) showed that a loop which proposes and selects on the same finite set keeps improving on that set while results elsewhere stall, and that the cure is to constrain both what is proposed and what is accepted. The table shows what was taken from it and what was added.

| Rule in RRSI | Here |
| --- | --- |
| Evolve on one set, report on held-out and unrelated sets | Three splits in time, plus hidden people |
| Noise floor measured from repeated runs | A gain must survive resampling of people |
| Extra cost must be paid for by gain | Rent: 0.002 of skill per piece |
| Prune components with no measured gain | Pruning pass after growth |
| Ledger of every edit, rejected ones included | Ledger of every attempt |
| Reserve room for untried components on a stall | Pairs of near misses on a stall |
| Screen candidates for leaked benchmark content | Leak check: scramble the future, earlier features must not change |
| Not in RRSI | Known-answer worlds, the critic, a placebo for the personal piece, and repeating the run with different hidden people |

### Test 1: worlds with a known answer

Five invented worlds, each with different mechanisms planted. "Full size" is 60 people for 240 days. "LifeSnaps size" is 33 people for 70 days with 40% of readings missing. Each cell is planted mechanisms found, then unplanted mechanisms wrongly grown.

| World | Planted | Full size, 4 runs | LifeSnaps size, 6 runs |
| --- | --- | --- | --- |
| Noise only | Nothing | none to find; 0 of 32 wrong | none to find; 2 of 48 wrong |
| Separate streams | Own memory | 4 of 4; 0 of 28 wrong | 6 of 6; 0 of 42 wrong |
| Coupled streams, actions | Coupling, action | 8 of 8; 0 of 16 wrong | 12 of 12; 0 of 24 wrong |
| Adds a slow axis, a two-day delay, a weekly rhythm | Coupling, action, delayed action, weekly rhythm | 16 of 16; 0 of 12 wrong | 24 of 24; 0 of 18 wrong |
| Adds a state-dependent response and personal responses | Coupling, action, state-dependent response, personal slopes | 16 of 16; 0 of 8 wrong | 18 of 24; 0 of 12 wrong |

- **At full size the harness was exact:** 44 of 44 planted mechanisms found, 0 of 96 unplanted ones grown.
- **At LifeSnaps size it was mostly right, with known blind spots.** It missed the state-dependent response in 4 of 6 runs and personal slopes in 2 of 6. Its two wrong pieces came in one noise-only run, each barely above the rent (0.0026 and 0.0021).
- **The grown model beat the free-form one everywhere.** Boosted trees given the whole bench scored lower on the exam in every world, and far lower at LifeSnaps size (0.18 against 0.33 in the last world).
- **The test caught a fault in the harness.** An early version grew "personal slopes" where none were planted. The cause was a per-person constant that belonged in the baseline. It is now part of the baseline and the false growth is gone.

### Test 2: LifeSnaps nights

Six streams from the night, seven from the day before, 33 people with at least 40 nights of heart data. The loop was run six times, each time hiding a different quarter of the people.

| Family of pieces | Grown in |
| --- | --- |
| Own memory | 6 of 6 runs |
| Action | 5 of 6 |
| Weekly rhythm | 1 of 6 |
| Coupling, delayed action, state-dependent response, nonlinear, personal slopes | 0 of 6 |

| Model | Exam skill |
| --- | --- |
| Grown model, people it learned from | 0.076 |
| Grown model, people it never saw | 0.059 |
| Memory of similar past days | 0.035 |
| Free-form boosted trees | -0.007 |
| "Tonight will be like last night" | -0.49 |

- **The converged model is small:** each stream's own recent past plus what the person did that day. By stream, exam skill was 0.22 for sleeping heart rate, 0.15 for heart rate variability, 0.04 for skin temperature and about zero for the rest.
- **No coupling.** Once a stream's own past is known, last night's other streams added nothing (between -0.007 and 0.000 when offered). The known-answer test says coupling of the planted strength would have been found at this size, so this is informative. The absence of personal slopes and state-dependent responses is not, because the harness often misses those at this size.
- **The critic found nothing left** (-0.03), and 80% intervals held 82% of exam nights.
- **Selection flatters.** Skill on the selection days was 0.112 against 0.076 on the exam. The exam is the number to trust.

### Where this points

Daily summaries from one watch do not show a whole person. They show separate streams with short memories. Exam 1 showed the opposite picture for meals: a strong, fast, personal response. A working hypothesis follows, to be tested and not assumed: **the holistic part of a person lives in how they respond to known loads, and in links between those responses across body systems, more than in day-to-day values.** If so, the model's state is mostly a small set of personal response parameters that drift slowly, and good hardware is a sensor plus a short standard protocol.

Directions the harness should be able to host next, each as a new kind of world, piece or species:

- **Event worlds.** Forecast the response to a known load from a person's earlier responses. Meals in CGMacros, exercise in the Pulse simulator, the daily protocol in Phase 1. The test for holism is whether one system's response parameters predict another's.
- **A model trained on simulated bodies that personalises by reading.** One network sees many simulated people and learns to infer any person from their history, with no per-person training. The simulator is grown until a critic cannot tell simulated people from real ones. A sensor that does not exist yet can be simulated and priced. This needs a graphics processor.
- **Memory.** Already a species. It loses now and should gain as data grows.
- **A model that asks.** It chooses the next measurement by how much uncertainty it removes per rupee.
- **A proposer.** The critic and the ledger tell a person or a language model where a piece is missing. They write it, the known-answer test checks it, the harness judges it. [Dream-RSI](https://github.com/zhengkid/Dream-RSI) (Google DeepMind and others, September 2026) scores new search strategies against recorded history without rerunning; the ledger is kept so the same can be done here.

Limits: the loop finds only pieces someone has written. The invented worlds are simple and their effects strong, so passing them is necessary, not sufficient. Forecasts are one day ahead on squared error; uncertainty is checked afterwards and not yet optimised. The real-data run has 33 people.

## Simulation 1: virtual volunteers in Pulse

In a mechanistic simulator, three minutes of easy exercise turned a wearable from nearly blind to the body behind it into a fair estimator of it. The simulator could not test the harder question of holism, because its people have no individuality beyond the handful of numbers they are built from.

[Pulse](https://pulse.kitware.com/) is an open physiology engine from Kitware. Forty virtual healthy adults were drawn across its allowed ranges of sex, age, height, weight, body fat and resting heart rate, blood pressure and breathing rate. Each followed the same protocol: rest, an easy load for three minutes, recovery, a harder load for three minutes, recovery. Sensor noise was added at wearable levels (2 beats per minute per heart rate reading, 5 mmHg per cuff reading). Every result is leave-one-volunteer-out, and skill is the share of error removed compared with guessing the average of the others. Code and results: [`research/sim1_pulse/`](../research/sim1_pulse/).

The table shows how well quantities a wearable cannot measure were estimated from wearable signals alone, and for comparison from a four-item questionnaire (sex, age, height, weight).

| Hidden quantity | Rest only | Rest + easy load | Rest + both loads | Questionnaire only |
| --- | --- | --- | --- | --- |
| Resting stroke volume | 0.61 | 0.86 | 0.90 | 0.06 |
| Resting cardiac output | 0.46 | 0.79 | 0.86 | 0.59 |
| Basal metabolic rate | 0.18 | 0.88 | 0.89 | 0.99 |
| Total lung capacity | -0.06 | 0.72 | 0.86 | 1.00 |
| Blood volume | 0.12 | 0.64 | 0.60 | 1.00 |
| Lean body mass | 0.12 | 0.54 | 0.56 | 0.91 |
| Body fat fraction | -0.04 | 0.02 | 0.10 | 0.30 |
| Age | -0.02 | 0.03 | 0.02 | asked |

- **A load reveals the body.** From resting signals alone, body size and metabolism were close to invisible. One easy load lifted metabolic rate from 0.18 to 0.88 and lung capacity from -0.06 to 0.72, with nothing asked of the person.
- **The questionnaire is hard to beat here, and that is the simulator's doing.** Pulse computes metabolic rate, blood volume and lung capacity from sex, age, height and weight by formula, so four questions recover them almost exactly. Real bodies are not formulas. Stroke volume and cardiac output are not derived that way, and there the loads helped most: with questionnaire, rest and both loads together they reached 0.91 and 0.92.
- **One system's response reveals another's when a trait is hidden.** With nothing known about the person, the heart's response to the harder load predicted the fall in oxygen saturation (-0.03 to 0.80), the rise in breathing rate (0.73 to 0.91) and the change in skin temperature (0.19 to 0.59). Once the questionnaire was known it added nothing, because body size is the only trait the systems share in Pulse and the questionnaire gives it away.
- **Responses carry over between loads.** The easy-load response alone predicted the heart rate rise under the harder load with skill 0.73 and the breathing rise with 0.86.
- **Responses add ways to differ.** Resting features showed one independent axis of difference between people. With responses included there were four. With 40 people this count is rough.
- **Body fat and age stayed hidden** by every route.

What this does and does not show:

- It supports the hypothesis from the harness section in one respect: responses to a known load carry far more about a person than resting values. It supports the hardware idea that a short protocol can be worth as much as an extra sensor.
- It cannot test holism in people. Pulse's volunteers have no fitness level, no illness and no change over time. The only hidden trait is body size. The Phase 1 daily load is where that test happens.
- The numbers are Pulse's, not human. Pulse accepts healthy adults only: ages 18 to 65, resting heart rate 60 to 100, blood pressure up to 120/80.
- A fifth of the volunteers reached their maximum heart rate in the harder load. The next run should scale the load to body size.

## Harness v1: responses, honest uncertainty and a memory

The second version of the harness forecasts a person's response to a known load and is scored on honest uncertainty. On invented worlds it found 59 of 60 planted mechanisms and grew none of 256 unplanted ones. On real meals it converged on four things: the state before the meal, who the person is on paper, a personal level, and the meal itself. Its critic then found something missing, two new pieces were proposed with predictions written first, and both were accepted, with a mixed result on the exam.

Code and results: [`research/harness/`](../research/harness/).

What changed from v0:

- **Events.** The unit is one load and the response to it. The empty model is the population average, so the harness can say what being this particular person is worth.
- **Honest uncertainty.** Every forecast is a mean and a spread, scored in nats with the Gaussian log score. A nat is a unit of information; a gain of 0.25 nats is roughly what removing 40% of squared error gives. Spreads are estimated on events held back from fitting, so a flexible piece cannot look sharper than it is.
- **Personal level in three forms.** One number per person per response channel, or one or two traits shared across channels. If shared traits are enough, one body system's responses inform another's.
- **A memory.** Described next.

### The memory

[Self-Improvement Memory](https://arxiv.org/abs/2611.18856) (Google, November 2026) studies how to keep improving a harness after the benchmark or the model changes. Its answer is a structured record for whoever does the improving. Entries are grouped by a hypothesis about a root cause. Each attempt stores the change, the reason, the outcome predicted before evaluation, the outcome observed, and where it happened. The record moves to the next setting with the harness, and there it outperformed carrying the harness alone.

The harness now keeps the same record. The "benchmarks" are worlds: LifeSnaps nights, CGMacros meals, Pulse volunteers, later Phase 1. A root cause is a hypothesis about what the model lacks, such as "people differ in how strongly they respond". There are 14 hypotheses and 36 attempts so far. Predictions are committed to the repository before the run they are about, outcomes are filled in from results files, and failures stay in.

### Test 1: worlds with a known answer

Six invented event worlds with different mechanisms planted, at three data sizes.

| Size | Planted mechanisms found | Unplanted ones wrongly grown |
| --- | --- | --- |
| 60 people, 40 events each | 59 of 60 | 0 of 256 |
| 44 people, 33 events each (CGMacros size) | 74 of 75 | 4 of 320 |
| 32 people, 8 events each | 56 of 75 | 7 of 320 |

- **It tells a shared trait from separate levels.** Where one trait shared by all channels was planted, it chose "one shared trait". Where separate levels were planted, it chose one number per channel.
- **Eight events per person is too few.** At that size it missed a quarter of what was planted, including personal gain in every run.
- **Every added piece is another chance of a false alarm.** Adding two pieces in round 2 raised wrong growth at CGMacros size from 2 of 260 to 4 of 320.

### Test 2: CGMacros meals

44 people, 1,464 meals, four response channels: mean glucose rise over two hours, peak rise, time to peak, and heart rate change. Six runs, each hiding a different quarter of the people. Round 1 is the harness as first written. Round 2 adds the two pieces proposed after the critic's finding.

| Family of pieces | Round 1 | Round 2 |
| --- | --- | --- |
| State before the meal | 6 of 6 | 6 of 6 |
| Who the person is on paper (clinic values, age, sex) | 6 of 6 | 6 of 6 |
| Personal level | 6 of 6 | 6 of 6 |
| The meal | 4 of 6 | 4 of 6 |
| Carry-over from earlier responses | 3 of 6 | 2 of 6 |
| Free-form remainder (new) | not offered | 4 of 6 |
| Spread depends on who the person is (new) | not offered | 4 of 6 |
| Curve in the load, spread by person | 0 of 6 | 1 of 6 each |
| State-dependent response, personal gain, coupling, spread by load | 0 of 6 | 0 of 6 |

| Score | Round 1 | Round 2 |
| --- | --- | --- |
| Exam, people it learned from | 0.237 nats (skill 0.38) | 0.249 nats (skill 0.39) |
| Exam, people it never saw | 0.251 nats (skill 0.39) | 0.231 nats (skill 0.36) |
| Selection days | 0.272 nats | 0.307 nats |
| Free-form boosted trees alone, exam | 0.211 nats (skill 0.34) | same |
| Critic's leftover | 0.10 | -0.03 |
| 80% intervals held | 85% | 85% |

- **Most of the forecast needs none of the person's own meals.** With no personal level, the state before the meal and the person's traits on paper already scored 0.185 nats, about four fifths of the full 0.237. People the loop never saw were forecast as well as those it learned from.
- **The meal is the weakest of the four.** It added about 0.02 nats, against 0.10 to 0.12 for the state before the meal. Two caveats: glucose rise and heart rate change are both measured from a starting level, so part of what "state" earns is regression to the mean; and meal logs are rough.
- **Glucose and heart responses share part of a personal trait.** With no personal level the exam score was 0.185 nats, with one trait shared by all four channels 0.213, with two 0.227, and with one number per channel 0.237. One shared trait recovers about half of what a personal level is worth. This is the first real-data sign for the hypothesis that holism lives in links between responses. It is small and from 44 people.
- **Round 2 is a mixed result.** Both new pieces passed the rules and the critic's leftover fell to zero. On the exam they added 0.013 nats for people the loop learned from and cost 0.020 for new people, while the selection score rose by 0.035. Selection flatters, as before. The memory records the pieces as accepted with that note, and they stay on probation.
- **The intervals are too wide.** 80% intervals held 85% of exam meals. Estimating spreads on held-back events is safe but cautious.
- **11 of 14 predictions held.** I was wrong about traits (I expected the personal level to absorb them) and about spread varying by person and by load.

### Test 3: does the memory help read a small dataset?

The paper's claim was tested in a simple form. A large invented study fills the memory, and a small study of the same kind of world (32 people, 8 events) follows. Families the large study grew need less evidence in the small one (80% of resamples instead of 90%), and families it never grew need more (95%). A control uses the memory of a different kind of world.

| Condition | Planted mechanisms missed | Wrongly grown | Mean exam score |
| --- | --- | --- | --- |
| Cold start | 36 of 120 | 16 of 512 | 0.220 nats |
| Right memory | 31 of 120 | 15 of 512 | 0.225 nats |
| Wrong memory | 32 of 120 | 16 of 512 | 0.219 nats |

The right memory helped a little and the wrong memory did no harm, but the gap between them is within noise for 48 runs. In this form the claim is not shown. The likely reason is that our loop already offers every piece every round, so the memory cannot change what gets tried, only how strict the test is. In the paper the memory steers a proposer that writes new changes. That is where it worked here too: round 2's pieces came from the critic and the record, with predictions that held.

### What this says

- The first event model is: state before the load, traits on paper, a personal level, the load. Personal gain and state-dependent responses are not supported at 44 people; the known-answer test found personal gain of the planted strength in 4 of 5 runs at this size.
- Spread should depend on who the person is.
- Traits on paper matter more than expected. Phase 1 should record them carefully for every volunteer.
- The improvement loop is closed: critic, hypothesis, prediction, piece, known-answer test, run, memory.

Not done: the Pulse world with eight loads per volunteer. Only 7 of 32 volunteers finished before it was stopped, because this two-core machine could not run it beside the other tests in reasonable time. Its predictions are already committed. The known-answer test also says eight events per person is too few, so that world should be rerun with more loads per volunteer.

Limits: one real dataset of 44 people over ten days. Responses are assumed Gaussian, which glucose peaks are not. The free-form remainder says something is missing without saying what.

## How we will know it is right

The model earns trust by passing seven exams, each with a threshold written down before the data is opened.

1. **Forecast.** Next-day and next-week state beats two plain baselines: the person's own average and yesterday's value.
2. **Challenge.** It predicts the response to the stand test and step test before they happen.
3. **Clinic day.** It predicts each clinic measurement from home data before it is taken. This is the labs-on-the-wrist claim, turned into an exam.
4. **Missing inputs.** Skill falls gradually, not suddenly, as streams are removed.
5. **Honest uncertainty.** Its 90% intervals contain the truth about 90% of the time.
6. **Transfer.** It holds on new people, new devices and Indian participants without retuning.
7. **Intervention.** A version given the action beats a version without it on matched histories, and gets the direction and delay of the effect right.

## Limits and risks

The main risk is mistaking prediction for understanding, and the design keeps the two apart.

- **Association is not cause.** Models trained on observed data learn what goes together. SensorWM's authors say the same of their counterfactuals. Only planned actions, such as the challenge tests and alternating weeks, give interventional evidence.
- **Simulations test code, not bodies.** A model that recovers the truth in a toy world has shown only that the pipeline works.
- **Scale.** Apple and Google train on millions to billions of hours. Our edge is dense, action-labelled, clinic-calibrated data, not volume.
- **Mind is the least observable part.** Self-report stays the main source, and the model must not infer mental states from pulse or movement.
- **Public data is mostly not Indian** and several sets restrict commercial use. Findings from them are hypotheses until the transfer exam is passed.
- **Regulation.** A model that advises on health is a medical device in India once it has a medical intended use. This stays research until that route is planned.
- **False reassurance.** "No alert" must never read as "all is well". Abstention and visible gaps are part of the interface.

## Sources

Checked on 29 November 2026. Preprints are marked; treat their numbers as provisional.

- [HealthFormer: simulating clinical interventions with a generative multimodal model of human physiology](https://arxiv.org/pdf/2604.27899) (preprint)
- [SensorWM: personalized coaching via coachable health age and counterfactual world models](https://arxiv.org/pdf/2611.08568) (preprint)
- [Rethinking World Models for Biosignals](https://arxiv.org/pdf/2610.17510) (preprint)
- [Multimodal EEG World Model for wearable seizure detection](https://www.medrxiv.org/content/10.64898/2026.07.20.26358450v1.full) (preprint)
- [Apple WBM: foundation models of behavioral data from wearables](https://arxiv.org/pdf/2507.00191)
- [Google SensorLM](https://arxiv.org/pdf/2506.09108)
- [Delphi-2M (Nature, 2025)](https://www.nature.com/articles/s41586-025-09529-3)
- [PaPaGei open PPG foundation model](https://github.com/Nokia-Bell-Labs/papagei-foundation-model)
- [NHANES 2011-2014 wrist accelerometry on PhysioNet](https://www.physionet.org/content/minute-level-step-count-nhanes/1.0.2/)
- [LifeSnaps](https://zenodo.org/record/6826682)
- [RRSI: Regularized Recursive Self-Improvement of Agent Harnesses](https://arxiv.org/abs/2609.24972)
- [Dream-RSI](https://github.com/zhengkid/Dream-RSI)
- [Self-Improvement Memory Enables Continual Recursive Self-Improvement](https://arxiv.org/abs/2611.18856)
- [CGMacros](https://physionet.org/content/cgmacros/1.0.0)
- [VitalDB](https://physionet.org/content/vitaldb/1.0.0/)
- [AI-READI](https://fairhub.io/datasets/2)
- [SeizeIT2](https://openneuro.org/datasets/ds005873)
- [Pulse Physiology Engine](https://pulse.kitware.com/)
- [The Virtual Brain: modelling epilepsy](https://docs.thevirtualbrain.org/tutorials/tutorial_3_ModelingEpilepsy.html) and [30 virtual epilepsy patients on EBRAINS](https://ebrains.eu/news-and-events/2025/thirty-new-personalised-virtual-brain-twins-offer-ground-truth-for-epilepsy)
