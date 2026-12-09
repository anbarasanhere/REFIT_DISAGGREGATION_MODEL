# REFIT Appliance Disaggregation

## Overview

I developed a reproducible REFIT analysis to answer a practical question:
can whole-home electricity readings reveal a washing machine's power use
without using appliance readings as model inputs?

The project brings together a raw-data audit and cleaning workflow for House
1, exploratory analysis across four homes, and a model trained on official
cleaned data and evaluated on a household held out from training. Python
scripts, milestone notebooks, shared configuration, tests, and reports make
each stage easy to follow and rerun. Together, they provide an end-to-end
foundation for appliance-level energy analysis and a clear path for expanding
the work.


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

## Reproducible workflow and scope

The project has two related data paths:

1. **Raw-data preparation:** audit and clean the raw House 1 files. The source
   files are read-only; the cleaning script writes separate outputs.
2. **Appliance disaggregation:** explore and model washing-machine usage using
   the official cleaned REFIT files. The model uses whole-home aggregate power
   and features derived from it; appliance readings provide the target, not
   model inputs.

The model is trained on Houses 1 and 10, validated on House 2, and tested on
held-out House 17. Scripts, milestone notebooks, shared configuration,
declared dependencies, and tests make the steps repeatable. This is a
small-scale proof of concept: raw-data cleaning is demonstrated on one home,
and model evaluation covers four homes with one held-out test home. It is not
a production-ready disaggregation service; see the [performance summary](#model-performance)
and [detailed results](RESULTS.md).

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

## Model performance

The model uses whole-home aggregate readings and aggregate-derived features
only. It was trained on Houses 1 and 10, validated on House 2, and evaluated
on the held-out House 17. On 594,435 eligible test minutes, actual washing
machine energy was 55.2538 kWh.

| Test approach | MAE (W) | RMSE (W) | Predicted energy (kWh) | Active-load F1 |
| --- | ---: | ---: | ---: | ---: |
| Always-off baseline | 5.577 | 92.429 | 0.0000 | 0.000 |
| Hour-profile baseline | 22.400 | 94.222 | 173.5498 | 0.011 |
| HistGradientBoosting model | 10.325 | 91.414 | 59.6019 | 0.233 |

The trained model estimated total test energy about 7.9% above actual and
improved on the hour-profile baseline. However, the always-off baseline had
lower MAE because washing-machine readings are mostly inactive, and the
model's active-load F1 shows that minute-level activity detection remains
weak. This is a promising learning exercise, not a production-ready appliance
detector. Active-load metrics use a 50 W threshold. See [full results](RESULTS.md)
and the [held-out prediction plot](outputs/figures/model_actual_vs_predicted_24h.png)
for details.

## Potential savings use case and limitation

The proposed opportunity is an opt-in insight suggesting off-peak washing.
Shifting a wash may lower a customer's bill under a time-of-use tariff and
reduce demand during grid peak hours, but changing the time alone does not
necessarily reduce total electricity use.

The project has not yet shown that customers use fewer kWh: it includes no
customer intervention or control-group results. A pilot should compare
participating and control households, track peak-hour washing share, and
monitor kWh per observed wash day to test for real energy reduction. Given the
model's low active-load F1, this remains a cautious pilot idea rather than a
precise individual recommendation. See [the utility recommendation](Recommendation.md).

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

I developed this project through a planned, milestone-based cycle, guiding the
scope and reviewing decisions at each stage. I used an AI assistant with
Copilot SDK in VS Code to help refine code and documentation, generate tests,
and review outputs. I checked the code and results with tests and data
validation before documenting them. All reported results were generated from
the supplied data using the code in this repository.
