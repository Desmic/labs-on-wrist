# Simulation 0: synthetic-body bench

A toy world with a known truth, used to test study designs and analysis code before real data exists. Everything in it is invented; it says nothing about real physiology.

```bash
pip install numpy
python3 sim0_synthetic_body.py     # about 20 seconds
```

What it asks:

1. How many of the four true hidden axes does the data reveal, for different study lengths?
2. How well can tomorrow be predicted from today, with and without logged actions, with a personal model, a shared model, or shared-then-personal?

3. Which streams are worth their cost, and what would a sensor we have not built be worth? The model's own filter answers both.

Results and what they suggest are written up in [`docs/WORLD_MODEL_DESIGN_V0.md`](../../docs/WORLD_MODEL_DESIGN_V0.md#simulation-0).
