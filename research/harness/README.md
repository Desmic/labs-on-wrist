# Growth harness

Nobody knows the right architecture for a whole-person health model, so this does not pick one. It starts from the emptiest model (each person is their own average), adds one piece at a time, keeps a piece only if forecasts improve on data the loop did not fit, and stops when a separate critic finds nothing predictable left in the errors. The write-up is in [`docs/WORLD_MODEL_DESIGN_V0.md`](../../docs/WORLD_MODEL_DESIGN_V0.md).

There are two versions side by side. **v0** (`harness.py`) forecasts daily values one day ahead. **v1** (`events.py`) forecasts a person's response to a known load, scores forecasts on honest uncertainty, and keeps a memory of what was tried.

## Files

| File | What it does |
| --- | --- |
| `harness.py` | The pieces, the growth loop, pruning, the critic, the leak check, the ledger |
| `worlds.py` | Five invented worlds with a known answer, and a loader for LifeSnaps nights |
| `species.py` | Other kinds of model judged by the same exam (similar-past-days memory, "like yesterday") |
| `run_known.py` | Does the harness grow what was planted, and nothing else? |
| `run_lifesnaps.py` | Grow on real data, six times, each time hiding a different quarter of the people |
| `report.py` | Prints the known-answer scoreboard |
| `events.py` | v1: the event harness. Pieces for load, state, traits, carry-over, personal level and gain, and the spread of the forecast |
| `worlds_events.py` | Six invented event worlds with a known answer, and loaders for CGMacros meals and Pulse volunteers |
| `run_events.py` | Runs v1 on the known-answer worlds, CGMacros or Pulse |
| `memory.py`, `memory.json` | What was tried, why, what was predicted beforehand and what happened, carried from world to world |
| `run_memory_test.py` | Does the memory help the harness read a small dataset? |
| `results_*.json` | Aggregate results (v0: 29 November 2026; v1: 4 December 2026). No individual records. |

## Run

```bash
pip install numpy pandas scikit-learn
export OMP_NUM_THREADS=1                       # the fits are small; extra threads only slow them down
python3 -I run_known.py results_known_full.json 4 full       # about 4 minutes
python3 -I run_known.py results_known_small.json 6 small     # about 2 minutes
python3 -I report.py results_known_full.json results_known_small.json
python3 -I run_lifesnaps.py /path/to/rais_anonymized results_lifesnaps.json 6   # about 1 minute
```

LifeSnaps download steps are in [`../exam3_lifesnaps/`](../exam3_lifesnaps/).

## The rules

1. **Three splits in time, two groups of people.** Each person's days are cut into learn (first half), select (next quarter) and exam (last quarter). A quarter of the people are hidden from the loop altogether. Weights are fitted on learn, pieces are chosen on select, and the exam is used once, at the end.
2. **Noise floor.** A gain must be positive in at least 90% of resamples of people.
3. **Rent.** A piece must add at least 0.002 of skill, where skill is the share of error removed compared with each person's own average.
4. **Pruning.** After growth, any piece whose removal costs less than the rent is removed.
5. **Stall move.** When no single piece passes, pairs of the nearest misses are tried once, at double rent.
6. **Placebo.** The personal piece must also beat itself with the people swapped.
7. **Leak check.** Everything from a chosen day onwards is scrambled; no feature for earlier days may change.
8. **Ledger.** Every attempt is recorded with its gain, including the failures.
9. **Repeat.** On real data the loop is run several times with different hidden people. A family of pieces counts as part of the converged model only if it is grown in at least two thirds of the runs.

Rules 1 to 5, 7 and 8 are adapted from RRSI (Google Research, 2026), which showed that a search loop reusing one finite set to propose and select overfits that set, and that constraining both the proposals and the acceptance fixes much of it. The placebo, the repeat rule, the known-answer worlds and the critic are additions for this problem.

## What v1 adds

- **Events.** The unit is one load and the response to it. The empty model is the population average, so the harness can say what "being this person" is worth and what can stand in for it.
- **Honest uncertainty.** Every forecast is a mean and a spread, scored with the Gaussian log score in nats. Spreads are estimated on events held back from fitting, so a flexible piece cannot look sharper than it is. Rent is 0.002 nats per forecast.
- **Personal level in three forms.** One number per person per response channel, or one or two traits shared across channels. If a shared trait is enough, one body system's responses inform another's.
- **Memory.** After "Self-Improvement Memory Enables Continual Recursive Self-Improvement" (Google, November 2026). Entries are grouped by a hypothesis about what the model lacks. Each attempt records the piece, the reason, the outcome predicted before the run, the outcome observed, and the world. Predictions are committed to git before the run they are about.

```bash
python3 -I run_events.py known results_events_known_full.json 4 full
python3 -I run_events.py cgmacros /path/to/CGMacros results_events_cgmacros.json 6
python3 -I run_events.py pulse /path/to/volunteers_events results_events_pulse.json 6
python3 -I memory.py                      # the record, with predictions judged
```

## Add a piece or a species

A piece is one entry in `COMPONENTS` in `harness.py`: a family name, any prerequisites, and a function that returns features for one stream from the cache. The cache only holds data from before the day being forecast, and the leak check tests every piece. A species is one function in `species.py` that returns forecasts for everyone from group A's learning days.

Before trusting a new piece, rerun `run_known.py`. The harness itself was corrected this way: an early version grew "personal slopes" in worlds where none were planted, and the cause was a per-person constant that belonged in the baseline.

## Limits

- The loop can only find pieces someone has written. The critic says whether something is missing, not what.
- The forecast is one step ahead on daily values. Responses to a known event, such as a meal or a standard load, need a second kind of world.
- Skill is measured on squared error. Uncertainty is checked afterwards (80% intervals) and is not yet part of what the loop optimises.
- The invented worlds are simple and their effects are strong. Passing them is necessary, not sufficient.
