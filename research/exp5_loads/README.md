# Experiment 5: do responses to different kinds of load share a personal trait?

Spec and predictions: [`../specs/EXPERIMENTS_ROUND1.md`](../specs/EXPERIMENTS_ROUND1.md), committed before the data was downloaded.

**Data.** Wearable Device Dataset from Induced Stress and Structured Exercise Sessions (PhysioNet, version 1.0.1; Open Data Commons Attribution License). Not in this repository.

**Run.** `python3 -I exp5_loads.py /path/to/dataset-folder results.json`

## Result: the question could not be answered with this instrument

The wristband detected heartbeats in 11% of cycling time and 8% of sprint time (median across sessions), against 69% during the seated stress task. The heart rate it reports during exercise is mostly the device's own fill-in:

- The typical heart rate rise from warm-up to cycling at 80 rpm was 9 bpm, with a quarter of sessions showing a fall. That is not physiology.
- The reference check failed. Resting heart rate should repeat across a person's three sessions (predicted above 0.6); the median correlation was 0.14.

With the reference check failed, the planned heart results are reported but not interpreted:

| Heart rate rise, pair of sessions | Correlation across people | 95% interval |
| --- | --- | --- |
| Stress with cycling (29 people) | 0.42 | 0.07 to 0.69 |
| Cycling with sprints (30) | -0.13 | -0.48 to 0.24 |
| Stress with sprints (30) | 0.17 | -0.24 to 0.54 |

No shared direction across the nine responses stood above chance (first direction 24% of variance; chance reaches 27%).

## What can be read

- **Skin conductance** does not depend on beat detection. Its rise repeated between the two exercise sessions (0.33, interval -0.07 to 0.64) and not between stress and exercise (-0.06 and -0.19). Thirty people cannot settle a correlation of 0.3.
- **Skin conductance and heart rate** in the same session share little (median 8% of variance), with the caveat above on heart rate.
- **Self-rated stress** moved with heart rate across the phases of a person's stress session: median within-person correlation 0.39 (positive in 72% of people), and 0.20 with skin conductance. The seated session is where the pulse sensor worked.
- **Exploratory, added after the planned analysis:** heart rate from detected beats in the final rest after exercise correlated 0.94 between a person's cycling and sprint sessions (12 people, interval 0.75 to 1.0). Beats were detected in only 15 to 24% of that rest.

## What it changes

- For hardware: a wrist optical sensor of this class does not measure heart rate during cycling or sprints. A response to a physical load has to be read either with motion-robust sensing (a chest strap or patch as reference in Phase 1) or in a still period straight after the load.
- For protocol design: the standard load in Phase 1 should end with a fixed still recovery, and the recovery is the measurement.
- For the working hypothesis: "traits shared across kinds of load" stays untested. It needs a dataset with a trustworthy heart signal during exercise.

## Departure from the spec

The first protocol version has no rest before exercise, so the rise is measured from the minute before the load in every session. This was fixed from the protocol timelines before any signal was read. The exploratory still-period analysis was added afterwards and is labelled as such.
