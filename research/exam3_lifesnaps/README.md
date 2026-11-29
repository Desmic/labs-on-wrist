# Exam 3: LifeSnaps within-person test

Inside one person over months: how much of each wearable stream is a personal baseline, how many independent directions day-to-day change has, how well tonight's body state can be forecast from last night and today, whether cheap streams can stand in for expensive ones, and whether the watch knows how the person says they feel.

Data is **not** in this repository. Download `rais_anonymized.zip` (615 MB, open access, CC BY 4.0) from [Zenodo record 7229547](https://zenodo.org/records/7229547) and extract only the `csv_rais_anonymized` folder; the MongoDB dump in the archive is 9.7 GB and is not needed.

```bash
pip install numpy pandas scikit-learn
unzip rais_anonymized.zip 'rais_anonymized/csv_rais_anonymized/*'
python3 -I exam3_lifesnaps.py /path/to/rais_anonymized results.json   # about 30 seconds
```

`results.json` holds the aggregate results from the first run (29 November 2026); it contains no individual records. Parts A to G in the file match the docstring at the top of the script. The write-up is in [`docs/WORLD_MODEL_DESIGN_V0.md`](../../docs/WORLD_MODEL_DESIGN_V0.md).

Notes for anyone rerunning this:

- Row *d+1* of the daily table holds the night that follows day *d*. This was checked from the data: a day's activity correlates with the next row's sleeping heart rate, not its own.
- "Daytime heart rate" is the mean from 09:00 to 21:00 in the hourly table, so no sleeping hour leaks into the inputs.
- Fitbit's `resting_hr` is smoothed across days, which makes it easy to "forecast". It is reported but should not be read as physiology.
