# Experiment 4: does the easy part of a load reveal fitness in real people?

Spec and predictions: [`../specs/EXPERIMENTS_ROUND1.md`](../specs/EXPERIMENTS_ROUND1.md), committed before the data was downloaded.

**Data.** Treadmill maximal exercise tests, University of Málaga (PhysioNet, version 1.0.1; PhysioNet Contributor Review Health Data License 1.5.0). Not in this repository.

**Run.** `python3 -I exp4_treadmill.py /path/to/dataset-folder results.json`

**What was measured.** For 709 adults (first test each; 86% men; mean peak oxygen use 46 ml/kg/min), the heart rate response in the warm-up and the first three minutes of rising speed, with 2 bpm of noise added per reading, against peak oxygen use from the whole test.

## Results

| Inputs | Skill for peak oxygen use |
| --- | --- |
| Questionnaire (age, sex, height, weight) | 0.33 |
| Questionnaire + heart rate while walking | 0.37 |
| Questionnaire + heart response in the easy part | 0.38 |
| Heart response alone | 0.16 |
| Questionnaire + heart response + breathing-rate response | 0.37 |

- **Primary.** The easy-part response adds 0.047 skill over the questionnaire (95% interval 0.019 to 0.074). The bar set in advance was a lower end above 0.02, and the prediction was a gain of 0.05 to 0.20. It misses both by a hair. Read plainly: a small real gain.
- **Most of that gain is already there while walking.** Heart rate at 5 km/h alone adds 0.037. The three minutes of rising speed add 0.010 on top (interval -0.006 to 0.026).
- **Sensitivity.** Standard protocol only (651 people): gain 0.052 (0.021 to 0.083). All ages: 0.033 (0.010 to 0.053). With boosted trees in place of a linear model the gain disappears (0.004, interval -0.033 to 0.040).

**Between a person's first and second test (82 people).**

| Quantity | Repeatability |
| --- | --- |
| Heart rate at the end of the easy part | 0.78 |
| Heart rate while walking | 0.68 |
| Ventilation at the end of the easy part | 0.66 |
| Peak oxygen use | 0.54 |
| Heart rate rise per km/h | 0.46 |
| Time to half the rise | 0.38 |

- Heart rate at a fixed easy load is the most repeatable quantity in the dataset, more repeatable than the lab's peak oxygen use.
- A change in the easy-part heart rate between tests did not go with a change in peak oxygen use (correlation +0.10, interval -0.13 to 0.33; predicted -0.2 to -0.5).

**Across body systems.** The heart's response improves the estimate of the breathing response (ventilation at the same moment) by 0.19 skill beyond the questionnaire (0.14 to 0.24), and by 0.11 when the treadmill speed is also known. In Pulse this link was absent.

## What it changes

- "A short standard load reveals hidden capacity" holds in real people only weakly for fitness, and mostly through heart rate at a fixed light load, which a wearable already sees whenever its wearer walks at a known pace.
- Heart rate at a fixed light load is a stable personal quantity (0.78). It is a level under a standard load, not a strength of response: the slope and the timing repeat much less (0.46 and 0.38).
- Responses of the heart and the lungs to one load are linked within a person beyond body size.

## Limits

Athletes, mostly men; the time between a person's tests is not given, so repeatability mixes measurement error with real change; peak oxygen use repeats only 0.54, which caps any skill against it; lab heart rate with noise added, not a wrist sensor; tests with boosted trees and with a linear model disagree on the size of the gain.
