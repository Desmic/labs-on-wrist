# Experiment 7: a second meal world

Spec and predictions: [`../specs/EXPERIMENTS_ROUND1.md`](../specs/EXPERIMENTS_ROUND1.md), committed before the data was downloaded.

**Data.** BIG IDEAs Lab Glycemic Variability and Wearable Device Data (PhysioNet, version 1.1.3; Open Data Commons Attribution License): 16 adults with a Dexcom G6 and an Empatica E4 for 8 to 10 days, food logs, and a standard cereal-and-milk breakfast on some mornings. Files used: Dexcom, Food_Log, HR and Demographics. Not in this repository.

**Run.**

```bash
python3 -I exp7_meals2.py /path/to/dataset-folder results.json
python3 -I ../harness/run_events.py bigideas /path/to/dataset-folder ../harness/results_events_bigideas.json 6
python3 -I ../harness/run_events.py known ../harness/results_events_known_bigideas.json 5 bigideas
```

## Primary result: an identical breakfast shows the person

The share of variance in the two-hour glucose rise that lies between people:

| Meals | Share between people | 95% interval | People, meals |
| --- | --- | --- | --- |
| The standard breakfast (56 g carbohydrate every time) | 0.62 | 0.10 to 0.83 | 9, 29 |
| All breakfasts | 0.13 | 0.00 to 0.31 | 15, 139 |
| All meals | 0.05 | 0.00 to 0.11 | 15, 500 |

- With the load held fixed, the person accounts for about six tenths of the response. With free meals, about one twentieth. The prediction was 0.4 to 0.6; the estimate is just above it, and nine people leave a wide interval.
- The same holds for the glucose peak (0.55, interval 0.00 to 0.80).
- Sensitivity, added after the planned analysis: with food-log lines within 30 minutes merged into one meal, 0.69 (0.24 to 0.86; 10 people, 31 breakfasts).
- A person's mean rise did not go with their mean glucose before the meal (0.12) or their HbA1c (0.02) across nine people. Whatever sets it is not in those two numbers.

## Secondary: does the model grown on CGMacros grow again?

Event harness, six runs, 15 people and 500 meals.

| Piece | CGMacros (44 people) | Here (15 people) |
| --- | --- | --- |
| State before the meal | 5 of 6 runs | 5 of 6 |
| The meal | 4 of 6 | 4 of 6 |
| Personal level | 6 of 6 | 3 of 6 |
| Questionnaire traits | 5 of 6 | 2 of 6 (two traits here, six there) |
| Heavy tails | 1 of 6 | 4 of 6 |
| Noise by traits | 5 of 6 | 0 of 6 |

- Exam score 0.194 nats (skill 0.28) for seen people and 0.164 for new people. Free-form model 0.163.
- Intervals are honest here: 50% intervals held 47%, 80% held 80%, 95% held 95%. The over-wide intervals on CGMacros are a property of that dataset, as the round 3 diagnosis said.
- Known-answer check at this size: 4 of 90 planted mechanisms missed, 16 of 475 grown wrongly (3.4%). Heavy tails were grown wrongly in 4 of 35 bell-curve runs, so 4 of 6 here is weak evidence.
- Heart rate before the meal: glucose-rise skill 0.40 with it and 0.36 without; glucose-peak skill 0.26 and 0.28. The two sets of runs grew different models, so this does not isolate the wristband input. No clear gain.

## What it changes

- The clearest support so far for the working hypothesis: a person shows in the response to a known, fixed load far more than in free living. This is measured directly, with logging error removed.
- State before the meal and the meal itself are kept on a second dataset and move to confirmed.
- Personal level as a model piece stays confirmed on one dataset: free meals here carry little of the person.
- Heavy tails go on probation: grown here, not on CGMacros.

## Data problems found

- Participant 15's food log is dated two weeks before their glucose record, with no overlap. Excluded, not shifted.
- Of 45 standard breakfasts, 11 were dropped because another food-log line with 15 g of carbohydrate or more started within two hours, and 4 for missing glucose readings.
- One food log has no header row and fewer columns; one heart-rate file uses a different timestamp format.
- Clock check: by the wristband's clock, mean heart rate is lowest between 03:00 and 05:00 in 14 of 16 people, so for them wristband and glucose sensor share local time. In the other two it is lowest at 07:00 and 08:00. One of them is participant 15, already excluded. For the other the wristband clock may be a few hours off; this is unknown and affects only the heart-rate inputs of one person.

## Limits

Nine people for the primary result. Adults with raised but sub-diabetic glucose. Meal times come from the food log. Wrist skin conductance and temperature were not downloaded (the source serves large files slowly), so "raw wrist signals" means heart rate only.
