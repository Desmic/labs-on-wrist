# Data model v1

The measurement and provenance layer: five input tables (person, source, observation, event, coverage) and one output table (estimate). The design and what loading four datasets showed are in [`docs/ARCHITECTURE_AND_DATA_MODEL_V1.md`](../../docs/ARCHITECTURE_AND_DATA_MODEL_V1.md).

| File | What it does |
| --- | --- |
| `schema.py` | The tables, the vocabulary of streams with units and plausible ranges, and the checker |
| `adapters.py` | Loads CGMacros, LifeSnaps, NHANES and the Pulse volunteers into the tables |
| `build_store.py` | Builds the store, runs the checker, writes a report of counts |
| `coverage_report.json` | Counts and problems from the first build (5 December 2026). No individual records |

```bash
python3 -I build_store.py /path/outside/the/repo/store coverage_report.json \
    cgmacros=/path/CGMacros lifesnaps=/path/rais_anonymized nhanes=/path/nhanes pulse=/path/volunteers
```

The store holds individual-level rows and must stay outside this repository.

To add a dataset, write one function in `adapters.py` that returns the five tables, then run the build. The checker reports anything that breaks the three rules: kinds kept apart, coverage stated, sources named and graded.
