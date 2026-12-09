# REFIT Appliance Disaggregation

## Overview:
We’re using real household electricity data to explore a simple question: can we estimate how much electricity a washing machine uses when we only look at the home’s total electricity meter?

A step-by-step, reproducible analysis of REFIT electricity data. It audits
and cleans raw House 1 readings, explores washing-machine activity across
4 homes, and tests whether aggregate power can estimate washing-machine
power in a previously unseen home.

This is an explainable data-science project, not a production
system. Each milestone has both a readable script and a Jupyter notebook for
learning, inspection, and small-case testing.


## Data

Placed supplied REFIT files in `Raw_data/` and `Cleaned_data/` at the
project root.

Raw files have `Time`, `Unix`, `Aggregate`, and `Appliance1` through
`Appliance9` columns. Official cleaned files also include `Issues`.
Appliance channels vary by household; the washing-machine mapping
checked against the official REFIT cleaned-data readme.

The raw and cleaned datasets are not included in this repository because the
local files total more than 14 GB. Obtain the REFIT files separately and place
them in the folders above. Small result summaries and figures are included;
large one-minute cleaned CSV/Parquet intermediates are generated locally by
the scripts and are not published.

## Setup

Use Python 3.12 or a compatible Python version:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

## Run the project

Run the milestones in order from the project root:

```bash
python src/audit_raw_house1.py
python src/clean_house1.py
python src/washing_machine_eda.py
python src/disaggregation_model.py
pytest -q
```

The audit and cleaning steps read raw House 1. EDA and modelling use official
cleaned REFIT files. Generated tables and large intermediates are saved under
`outputs/`.


## Milestone notebooks

Use Jupyter notebooks for step-by-step understanding and testing:

- `notebooks/00_project_setup.ipynb`: environment and data inventory.
- `notebooks/01_house1_audit_clean.ipynb`: House 1 audit, synthetic rule
  tests, full cleaning run, and output verification.
- `notebooks/02_washing_machine_eda.ipynb`: four-home washing-machine
  availability, threshold sensitivity, cycle detection, hourly/weekday
  profiles, and EDA plots.
- `notebooks/03_disaggregation_model.ipynb`: household-separated model
  training, baselines, metrics, and failure analysis.
- `notebooks/04_practical_implications.ipynb`: utility opportunity,
  pilot measurement, limitations, and low-resolution analysis.

The notebooks call the same functions used by the scripts. They are for
inspection and explanation; `src/` scripts remain the reproducible command-line
entry points.

Open the notebooks in VS Code with the Jupyter extension and run cells from
top to bottom. Start with `00_project_setup.ipynb`; then use the notebook for
each milestone. The M1–M3 notebooks rerun analyses and may take several
minutes. They intentionally show tests and intermediate outputs instead of
relying only on precomputed notebook results.

## Deliverables

- `DATA.md`: data coverage, quality findings, and House 1 cleaning decisions.
- `RESULTS.md`: washing-machine usage analysis, model evaluation, and
  interpretation.
- `Recommendation.md`: a utility-facing summary, including practical
  implications and limitations.
- Reproducible Python code and the figures referenced by the documents.

## Key decisions

- House 1 raw duplicate readings are averaged per Unix timestamp; Part 2 is
  preferred on exact overlap because it distinguishes unavailable readings
  with NaN.
- Invalid power values become missing, not zero. Short gaps are limited to
  two minutes and longer gaps are flagged.
- Washing-machine cycles use a 50 W threshold, 10-minute minimum duration,
  and up-to-five-minute internal pause merge. Missing minutes break a cycle.
- Model split is by household: Houses 1 and 10 train, House 2 validates, and
  House 17 is held out for testing.
- The model uses aggregate power and aggregate-derived time/window features
  only. It does not use other appliance channels as inputs.
- Shared paths, house/channel mappings, thresholds, split assignments, model
  settings, and random seed are defined in `src/config.py`.
- See [DATA.md](DATA.md), [RESULTS.md](RESULTS.md), and
  [Recommendation.md](Recommendation.md) for detailed assumptions, results,
  and limitations.

## AI tool disclosure

An AI assistant using Copilot SDK in VS Code helped refine code and
documentation, generate tests, and review outputs. All reported results were
generated from the supplied data using the code in this repository.
