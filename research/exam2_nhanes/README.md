# Exam 2: NHANES collapse map

For each of 53 lab values in NHANES 2011-2014: how much is explained by demographics, then cheap examination measures, then a week of wrist motion? And how much of each routine lab is contained in the others?

Data is **not** in this repository. Download these public files from the CDC for cycles G (2011-12) and H (2013-14) into one folder, named like `DEMO_G.xpt`:

`DEMO BMX BPX PAXHD PAXDAY PAXHR CBC BIOPRO GHB GLU INS HDL TCHOL TRIGLY ALB_CR VID TST VITB12`

Base URL: `https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2011/DataFiles/` (and `/2013/`). About 330 MB in total.

```bash
pip install numpy pandas scikit-learn
python3 -I exam2_nhanes.py /path/to/nhanes results.json   # about 5 minutes
```

`results.json` holds the full table from the first run (29 November 2026). Survey weights are ignored, so these are prediction results, not population estimates. The write-up is in [`docs/WORLD_MODEL_DESIGN_V0.md`](../../docs/WORLD_MODEL_DESIGN_V0.md).
