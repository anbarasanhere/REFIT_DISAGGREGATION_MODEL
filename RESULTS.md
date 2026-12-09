# Washing-Machine EDA and Results

## Analysis scope

This milestone uses official cleaned REFIT data for Houses 1, 2, 10, and 17.
The washing-machine channels were selected using the official appliance map:

| House | Washing-machine channel |
| ---: | --- |
| 1 | Appliance5 |
| 2 | Appliance2 |
| 10 | Appliance5 |
| 17 | Appliance4 |

No other appliance channel is used in these EDA calculations.

The official cleaned `Time` column is treated as UK local wall-clock time for
hour-of-day and weekday summaries, following the cleaned-data readme's
daylight-saving correction description. The exact analysis spans are:

| House | First minute | Last minute |
| ---: | --- | --- |
| 1 | 2013-10-09 13:06 | 2015-07-10 11:57 |
| 2 | 2013-09-17 22:08 | 2015-05-28 08:06 |
| 10 | 2013-11-20 11:31 | 2015-06-30 11:08 |
| 17 | 2014-03-06 16:23 | 2015-06-19 14:53 |

## Cycle rule

A minute is considered active when the washing-machine power is at least
50 W. A detected run must remain active for at least 10 minutes. Short pauses
of up to five minutes are merged into the same cycle.

The rule is deliberately simple and should be treated as an analytical
operational definition, not a physical measurement of the machine's internal
states.

The threshold sensitivity was tested at 20, 50, 100, and 200 W:

| House | 20 W cycles | 50 W cycles | 100 W cycles | 200 W cycles |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 428 | 427 | 531 | 159 |
| 2 | 359 | 476 | 507 | 277 |
| 10 | 677 | 678 | 1034 | 609 |
| 17 | 351 | 396 | 450 | 162 |

The 50 W choice is close to the 20 W count for Houses 1 and 10 and is within
about 13% for House 17. House 2 is more sensitive to the 20-to-50 W change.
Counts also change substantially at 100 W in Houses 1 and 10 and at 200 W
across homes. The threshold is therefore a transparent operational choice,
not a universally stable physical boundary.

## Availability and results

| House | Channel | Observed hours | Observed days | Observed share | Unobserved share | Issue minute share | Zero/near-zero share | Cycles | Cycles/observed day |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | Appliance5 | 13,335.15 | 555.63 | 86.96% | 13.04% | 1.81% | 98.07% | 427 | 0.7685 |
| 2 | Appliance2 | 11,157.42 | 464.89 | 75.30% | 24.70% | 1.51% | 95.03% | 476 | 1.0239 |
| 10 | Appliance5 | 12,497.18 | 520.72 | 88.71% | 11.29% | 1.65% | 91.09% | 678 | 1.3021 |
| 17 | Appliance4 | 10,517.62 | 438.23 | 93.25% | 6.75% | 4.01% | 97.58% | 396 | 0.9036 |

Mean cycle duration, peak power, and energy remain available in
[`outputs/washing_availability.csv`](outputs/washing_availability.csv).

Minutes marked by `Issues = 1` and missing target minutes were removed before
cycle detection. As a result, they are not counted as washing-machine off
time. `unobserved_share` is the share of the timeline without a usable target
minute after missing and issue-flagged readings are excluded. It is not a
fully validated sensor-uptime measure: zero-filled outage values in the
official cleaned data cannot always be distinguished from a genuine
appliance-off value. Zero/near-zero share counts readings at or below 10 W.

An aggregate-zero check found no multi-minute zero-aggregate run in the four
selected homes (the longest was one minute). This check cannot identify an
outage that zero-filled only the appliance channel while leaving aggregate
power present.

Mean cycle characteristics provide a direct comparison across the selected
homes:

| House | Mean cycle duration (minutes) | Mean peak power (W) | Mean cycle energy (Wh) |
| ---: | ---: | ---: | ---: |
| 1 | 35.60 | 1,994.78 | 289.66 |
| 2 | 60.26 | 1,526.82 | 409.36 |
| 10 | 95.95 | 1,773.94 | 577.00 |
| 17 | 35.65 | 1,434.81 | 244.57 |

## Required plots

The following plots were generated:

- [24-hour aggregate and washing-machine trace](outputs/figures/washing_24h_trace.png)
- [Detected washing-machine cycle](outputs/figures/washing_detected_cycle.png)
- [Cross-house cycle energy comparison](outputs/figures/washing_cross_house_energy.png)
- [Non-zero washing-machine power histogram by house](outputs/figures/washing_nonzero_power_histogram.png)

The 24-hour plot checks whether aggregate and washing-machine activity
move together. The detected-cycle plot shows the selected 50 W threshold,
cycle duration, and phase shape. The cross-house plot compares estimated
cycle energy in Wh. The histogram shows the distribution of positive
one-minute readings for all four homes; the 50 W line makes clear how much
observed power lies near the operational on/off boundary.

## Hour-of-day and weekday patterns

The reported profiles are means over available one-minute readings in UK
local time. They are descriptive summaries, not evidence that the apparent
peak hour or weekday is statistically different from other periods.

| House | Highest mean-power hour | Mean power at that hour (W) | Highest mean-power weekday | Mean power on that weekday (W) |
| ---: | --- | ---: | --- | ---: |
| 1 | 10:00 | 39.28 | Wednesday | 12.33 |
| 2 | 08:00 | 49.40 | Monday | 22.65 |
| 10 | 19:00 | 145.00 | Monday | 37.38 |
| 17 | 08:00 | 26.06 | Saturday | 17.02 |

House 10 has the largest average washing-machine power at its peak hour and
weekday. The differences are household-specific and should not be generalized
from four homes. Full profiles are available for [House 1 hourly](outputs/washing_house1_hour_profile.csv)
and [weekday](outputs/washing_house1_weekday_profile.csv), [House 2 hourly](outputs/washing_house2_hour_profile.csv)
and [weekday](outputs/washing_house2_weekday_profile.csv), [House 10 hourly](outputs/washing_house10_hour_profile.csv)
and [weekday](outputs/washing_house10_weekday_profile.csv), and [House 17 hourly](outputs/washing_house17_hour_profile.csv)
and [weekday](outputs/washing_house17_weekday_profile.csv).

## Interpretation

House 10 has the highest mean detected cycle duration and mean estimated
energy. Houses 1 and 17 have shorter mean durations and lower mean cycle
energy. Household differences may come from machine type, program choice,
hot-water behavior, appliance changes, or overlap with other loads.

Cycle counts should be normalised for coverage rather than compared directly.
The available shares differ by 18 percentage points across the selected
homes. The script reports cycles per observed day in the machine-readable
summary.

## Data-quality cautions

- Cleaned data contains zero-filled gaps and `Issues` flags.
- `Issues = 1` periods are not machine-off time.
- 50 W may combine standby/noise, low-power wash phases, and true heating
  or motor activity.
- The washing-machine channel may have changed or the appliance may have
  moved.
- The cycle detector may merge separate washing events if they are close
  enough and fall below the threshold for less than five minutes.
- Missing minutes are preserved as gaps. They break a cycle rather than being
  compressed away or merged into a neighboring active period.
- The official cleaned sampling is irregular before resampling and is not
  synchronised with every aggregate reading.
- The four selected homes are a small demonstration sample and should not be
  treated as representative of all REFIT homes or utility customers.

## M3: Appliance disaggregation model

### Household split

To test generalisation without random-minute leakage:

| Role | Houses |
| --- | --- |
| Training | 1 and 10 |
| Validation | 2 |
| Held-out test | 17 |

Model inputs were aggregate power, rolling aggregate mean and standard
deviation, aggregate differences, hour sin/cos, and weekday. Other appliance
channels were never used as model inputs.
Time-of-day and weekday features use the official cleaned `Time` column as
UK local wall-clock time.

### Model and baselines

The main model was `HistGradientBoostingRegressor`, with 100 iterations,
learning rate 0.08, 31 maximum leaf nodes, L2 regularization 1.0, and random
seed 42. These settings, the house/channel map, thresholds, and feature
windows are centralized in [`src/config.py`](src/config.py).
Hyperparameters were fixed rather than searched; validation results are
reported for comparison, and the held-out test home was not used for tuning.

The baselines were:

- always-off: predict zero every minute;
- hour-profile: predict mean washing-machine power for that hour, fitted from
  training homes only.

### Validation and held-out test

| Split | Model | MAE (W) | RMSE (W) | Actual energy (kWh) | Predicted energy (kWh) | Energy error (kWh) | Active precision | Active recall | Active F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Validation | Always-off | 16.641 | 167.713 | 175.7899 | 0.0000 | -175.7899 | 0.0000 | 0.0000 | 0.0000 |
| Validation | Hour profile | 32.076 | 167.030 | 175.7899 | 184.2134 | 8.4235 | 0.0294 | 0.0408 | 0.0341 |
| Validation | HistGradientBoosting | 33.638 | 180.005 | 175.7899 | 266.3152 | 90.5254 | 0.1915 | 0.3441 | 0.2461 |
| Held-out test | Always-off | 5.577 | 92.429 | 55.2538 | 0.0000 | -55.2538 | 0.0000 | 0.0000 | 0.0000 |
| Held-out test | Hour profile | 22.400 | 94.222 | 55.2538 | 173.5498 | 118.2960 | 0.0071 | 0.0281 | 0.0113 |
| Held-out test | HistGradientBoosting | 10.325 | 91.414 | 55.2538 | 59.6019 | 4.3481 | 0.2031 | 0.2731 | 0.2329 |

The held-out scores cover 594,435 eligible one-minute rows after removing
target-issue minutes and rows without a complete aggregate feature window.
On this evaluation subset, the model predicted 59.6019 kWh versus 55.2538 kWh
actual, an energy error of 4.3481 kWh (about 7.9%). It reduced MAE relative
to the hour-profile baseline but should not be interpreted as accurate cycle
detection: held-out active-load F1 was 0.2329. Always-off has lower MAE than
the trained model because the target is off most of the time, but it misses
all active load. It has higher RMSE than the model.

### M3 plots

- [Held-out actual vs predicted day containing a detected wash cycle](outputs/figures/model_actual_vs_predicted_24h.png)
- [Two-hour region around the largest absolute error](outputs/figures/model_failure_region.png)

The first plot shows the held-out day containing the longest detected washing
cycle, rather than an arbitrary contiguous interval. It is 2015-01-31 in the
cleaned House 17 local time. The cycle rule's 50 W threshold is shown for
context. The selected date is recorded in
[`outputs/model_results.json`](outputs/model_results.json).

### Failure cases

The largest absolute error was on 2015-05-26 at 07:58 UK local time: House
17's washing-machine channel measured 2,201.222 W, the model predicted
15.671 W, and aggregate power was 3,495 W (absolute error 2,185.551 W). This
is a missed active reading. The aggregate-only input cannot identify which
other appliances contributed to the whole-home load, so overlapping load is
a plausible explanation, not a verified cause. The practical response is to
inspect more labeled test homes and overlap cases before using the model for
individual decisions.

Other plausible failure causes include:

- simultaneous kettle, dishwasher, tumble dryer, or heater use;
- low-power washing phases hidden inside a larger aggregate load;
- short or unusual washing cycles not seen in training homes;
- different machine and household behavior in House 17;
- missing and `Issues = 1` periods, even though they were excluded;
- aggregate meter error and unsynchronised appliance measurements.

Rolling model features are computed on the complete one-minute time index.
Missing or flagged minutes are not removed before rolling calculations, so
feature windows do not jump across outages. Target rows flagged by `Issues`
are excluded from training and scoring while the aggregate measurement remains
available as an input.

The model is more suitable for population-level and approximate energy
analysis than precise per-minute or billing-grade cycle claims.

## Sources used

- [Murray, Stankovic, and Stankovic (2017), REFIT dataset paper](https://www.nature.com/articles/sdata2016122):
  used to understand the dataset's sampling, household, and appliance-monitor
  structure. The analysis uses the supplied cleaned files and states its
  limitations rather than assuming all homes or periods are equivalent.
- [Official REFIT cleaned-data readme](https://pureportal.strath.ac.uk/files/62090183/CLEAN_READ_ME_081116.txt):
  used for the house-specific appliance mapping and interpretation of
  daylight-saving correction, issue flags, and zero-filled periods.
