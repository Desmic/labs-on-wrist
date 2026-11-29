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
| [LifeSnaps](https://zenodo.org/record/6826682) | Zenodo; check the access terms of the current version | 71 people, over 4 months, Fitbit Sense data with surveys and mood check-ins | Within a person: learning curves, shared against personal, self-report as data |
| [CGMacros](https://physionet.org/content/cgmacros/1.0.0) | Open on PhysioNet; non-commercial share-alike licence | 45 people, 10 days, two glucose sensors, meals of known composition, Fitbit | Action and response: a logged action with a measured effect and delay |
| [VitalDB](https://physionet.org/content/vitaldb/1.0.0/) | Open, no agreement | 6,388 surgeries with high-resolution vital signs, drugs given and lab results | Action-conditioned dynamics at fine time resolution |
| [AI-READI](https://fairhub.io/datasets/2) | Public part under a licence; use limited to type 2 diabetes research | Over 1,000 people with a Garmin watch, glucose sensor, ECG, retinal imaging and labs | Any-subset inputs and cross-type collapse, if our use fits its terms |
| [SeizeIT2](https://openneuro.org/datasets/ds005873) | Open on OpenNeuro | 125 people with epilepsy; behind-ear EEG, ECG, muscle and motion, seizures labelled | The brain layer: what non-EEG signals carry about seizure state |
| [Pulse Physiology Engine](https://pulse.kitware.com/) | Open source, Apache 2.0, Python interface | A whole-body simulator: heart, lungs, nerves, hormones, kidneys, drugs | Virtual volunteers with known truth, run through the Phase 1 protocol |
| [The Virtual Brain](https://docs.thevirtualbrain.org/tutorials/tutorial_3_ModelingEpilepsy.html) | Open source | Brain-network simulator with the Epileptor seizure model; 30 open virtual epilepsy patients on EBRAINS | Synthetic seizures with known parameters for the brain layer |

The order I would run them in:

1. **Extend Simulation 0** with delays, missing streams and responses that depend on the starting state. It costs nothing and tests the analysis code before real data arrives.
2. **CGMacros action exam.** Predict the glucose response to a logged meal, with and without the meal as an input, shared against personal. This is the first real test of the world-model idea.
3. **NHANES collapse map.** How much of each lab value is explained by demographics, then cheap examination measures, then wrist motion.
4. **LifeSnaps learning curves.** The real-data version of Simulation 0's second experiment.
5. **Virtual volunteers in Pulse.** Run the stand test and step test on simulated people and check that the state estimator recovers the parameters we set.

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
- [CGMacros](https://physionet.org/content/cgmacros/1.0.0)
- [VitalDB](https://physionet.org/content/vitaldb/1.0.0/)
- [AI-READI](https://fairhub.io/datasets/2)
- [SeizeIT2](https://openneuro.org/datasets/ds005873)
- [Pulse Physiology Engine](https://pulse.kitware.com/)
- [The Virtual Brain: modelling epilepsy](https://docs.thevirtualbrain.org/tutorials/tutorial_3_ModelingEpilepsy.html) and [30 virtual epilepsy patients on EBRAINS](https://ebrains.eu/news-and-events/2025/thirty-new-personalised-virtual-brain-twins-offer-ground-truth-for-epilepsy)
