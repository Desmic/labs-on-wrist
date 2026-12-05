# Experiment 6: seizure data feasibility audit

Spec, go criteria and prediction: [`../specs/EXPERIMENTS_ROUND1.md`](../specs/EXPERIMENTS_ROUND1.md), committed before the data was opened. No forecasting performance is computed in this experiment.

**Data.** My Seizure Gauge Long-term Wearable Data (Zenodo record 17380899, version 1, CC BY 4.0). Not in this repository. Only counts are written out; no timestamps leave the analysis.

**Run.**

```bash
python3 -I remote_zip.py listing.json <archive urls>      # file listings without downloading
python3 -I audit.py /path/to/Mayo_1869.zip results_1869.json
```

## Step 1: all eight archives, from their listings

Each archive holds one Empatica E4 export per recording session and one text file of seizure times.

| Participant | Session files | Span of session starts (days) | Labelled seizures | Inside the span |
| --- | --- | --- | --- | --- |
| 1110 | 146 | 473 | 31 | 31 |
| 1869 | 182 | 199 | 26 | 24 |
| 1876 | 204 | 235 | 44 | 44 |
| 1904 | 220 | 367 | 31 | 27 |
| 1927 | 323 | 352 | 11 | 11 |
| 1965 | 366 | 363 | 241 | 241 |
| 1988 | 290 | 361 | 197 | 197 |
| 2002 | 339 | 362 | 56 | 56 |
| All | 2,070 | | 637 | 631 |

The separate `SeizureTimesOnly.zip` in the release names three other participants and is not an index for these eight.

## Steps 2 to 4: one participant (1869), downloaded and read

| Quantity | Value |
| --- | --- |
| Sessions, all with pulse wave (64 Hz), motion (32 Hz), skin conductance and temperature (4 Hz), heart rate (1 Hz) | 182 |
| Span of the recording | 201 days |
| Share of the span recorded | 94% |
| Typical session | 24 hours |
| Share of recorded time with detected heartbeats | 50% |
| Days recorded for at least 70% | 185 |
| Labelled seizures inside the recording span | 24 of 26 |
| Lead seizures (four hours or more after the previous one) | 20 |
| Lead seizures with the preceding 24 hours recorded for at least 70% | 17 |

Sensitivity: at 50% coverage 188 days and 17 seizures; at 90% coverage 180 days and 15 seizures.

**Clocks.** Each session's `info.txt` documents the wristband clock: the first row of every file is the session start as a unix timestamp in UTC. The seizure file is 26 bare ten-digit numbers with no header. They look like unix seconds and 24 fall inside the recording span, but the release does not say what they are, which clock they come from, or how the implant's clock was aligned to the wristband's.

## Verdict against the criteria

| Criterion | Result |
| --- | --- |
| At least 60 covered days | Yes: 185 |
| At least 10 eligible lead seizures | Yes: 17 (not 20) |
| Clock match documented | No |

By the rule set in advance this is not a go. The counts pass with room to spare; the documentation does not. The prediction named the clock as the likely point of failure, and it was.

**What unblocks it.** The release points to a describing article (Epilepsia, DOI 10.1111/epi.18466). If it states that the seizure files are unix seconds in UTC and how the implant clock was aligned, the criterion is met. Otherwise the question goes to the dataset's authors. A pipeline can be built and tested meanwhile; no forecasting result should be believed before this is settled.

## What it changes

- Seizure risk becomes a realistic first clinical forecast on public data: eight people, about a year each, 631 labelled seizures inside the recordings, raw signals from every sensor.
- Heartbeats are detected in half of the recorded time. Features that need beat-to-beat intervals will exist for about half of each day, mostly at rest. This repeats the lesson of Experiment 5.
- Two participants hold two thirds of all seizures, so results must be reported per person.

## Limits

One participant read in full. "Recorded" means the wristband was logging, not that it was worn well. Seizure labels come from implanted EEG devices and depend on those devices' detection settings.
