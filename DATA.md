# Data and House 1 Cleaning

## Data coverage

The supplied dataset contains 40 raw REFIT CSV parts and 20 official cleaned
CSV files. Each home is represented by two raw parts except House 14, which is
not present in this supplied data. The available cleaned homes are Houses 1–13
and 15–21.

The raw and cleaned files use:

- active power in Watts;
- one aggregate channel;
- nine individual-appliance channels;
- Unix time in seconds;
- a nominal 8-second sampling interval;
- a local `Time` column in the raw files.

The official cleaned-data readme describes sensors as being polled every 6–8
seconds and warns that readings, sensors, and appliance installations may not
be fully synchronised. It also describes daylight-saving corrections and
zero-filled cleaned gaps.

## Raw House 1 audit

The audit script [src/audit_raw_house1.py](src/audit_raw_house1.py) processed
both raw House 1 files and wrote the findings to
`outputs/house1_raw_audit.json`.

| Check | Raw Part 1 | Raw Part 2 |
| --- | ---: | ---: |
| Rows | 4,377,877 | 4,140,886 |
| Unparseable `Time` | 0 | 0 |
| Unparseable `Unix` | 0 | 0 |
| Negative power readings | 0 | 0 |
| Appliance readings above 4000 W | 3,038 | 911 |
| Aggregate readings above 100,000 W | 0 | 0 |
| Adjacent duplicate Unix values | 1,003,950 | 14,755 |
| Out-of-order Unix rows | 1 | 0 |
| Adjacent duplicate pairs with any power difference | 120,592 | 14,362 |

Part 1 had no missing values in `Time`, `Unix`, aggregate, or appliance
channels. Part 2 contained NaN values because the second database iteration
used NaN for unavailable sensors. The per-channel counts and shares are:

| Channel | Part 1 missing | Part 2 missing | Part 2 share |
| --- | ---: | ---: | ---: |
| Time | 0 | 0 | 0.00% |
| Unix | 0 | 0 | 0.00% |
| Aggregate | 0 | 188,973 | 4.56% |
| Appliance1 | 0 | 437,890 | 10.57% |
| Appliance2 | 0 | 459,468 | 11.10% |
| Appliance3 | 0 | 311,961 | 7.53% |
| Appliance4 | 0 | 510,963 | 12.34% |
| Appliance5 | 0 | 497,223 | 12.01% |
| Appliance6 | 0 | 342,337 | 8.27% |
| Appliance7 | 0 | 232,752 | 5.62% |
| Appliance8 | 0 | 390,705 | 9.44% |
| Appliance9 | 0 | 1,911,811 | 46.17% |

The raw parts overlap by 191,889 exact Unix values. They are not two
independent, mutually exclusive files. Part 1 covers Unix 1381327577 through
1412126827 (2013-10-09 through 2014-10-01 UTC), and Part 2 covers Unix
1403906269 through 1436529392 (2014-06-27 through 2015-07-10 UTC).

The audit compares each adjacent pair of repeated Unix timestamps channel by
channel, treating two missing values as equal. Of 1,003,950 repeated pairs in
Part 1, 120,592 pairs differed in at least one power channel. Of 14,755
repeated pairs in Part 2, 14,362 differed in at least one channel. This
supports averaging duplicate power readings rather than assuming duplicates
are identical snapshots. The comparison is pairwise and does not claim that
every non-adjacent repeated timestamp has been compared.

The positive timestamp intervals are irregular. The most common interval was
2 seconds in Part 1 (28.80% of 3,373,925 positive intervals) and 7 seconds in
Part 2 (42.52% of 4,126,130). Only 4.83% of Part 1 intervals, compared with
86.43% of Part 2 intervals, fell between 6 and 8 seconds inclusive. Intervals
exactly 8 seconds were 1.27% and 21.50%, respectively. Intervals over 20
seconds were uncommon in both files (0.14% and 0.12%, respectively), but the
longest gaps were substantial:

| File | Longest gap (days) | Gap start (UTC) | Gap end (UTC) |
| --- | ---: | --- | --- |
| Part 1 | 41.60 | 2014-01-24 01:56:25 | 2014-03-06 16:23:19 |
| Part 2 | 8.65 | 2015-05-10 23:36:10 | 2015-05-19 15:10:21 |

The audit found no mismatch between `Time` and Unix when treating the naive
`Time` strings as UTC. It did find a clock difference at the first
raw-versus-cleaned sample: the raw first row was at Unix 1381327577 and
`2013-10-09 14:06:17`, while the cleaned preview began at Unix 1381323977
and `2013-10-09 13:06:17`. Because the official readme describes daylight
saving correction, this is a clock-basis difference, not evidence that raw
`Time` itself disagrees with raw Unix. The cleaning pipeline uses raw Unix as
its UTC anchor and does not apply a global one-hour correction.

## Cleaning decisions

The pipeline [src/clean_house1.py](src/clean_house1.py) uses these rules:

1. **Canonical timestamp:** Unix time is treated as the UTC anchor. It is
   converted to timezone-aware UTC and may be converted to `Europe/London`
   for human-facing plots and future usage-pattern analysis.
2. **Part overlap:** for an identical Unix timestamp, prefer the later
   database iteration (Part 2). Part 2 distinguishes unavailable sensors with
   NaN, whereas Part 1 used zero for unavailable sensors.
3. **Duplicate timestamps:** within each raw part, mean all power channels
   that share a Unix timestamp. Invalid or missing readings are excluded
   from that mean.
4. **Invalid readings:** negative aggregate and appliance readings become
   missing. Appliance readings above 4000 W become missing. Aggregate readings
   above 100,000 W become missing.
5. **Resampling:** all power channels are resampled to UTC one-minute means.
6. **Short gaps:** forward-fill only at most two consecutive minutes. This
   follows the assignment's suggested short-gap scale and does not claim to
   reconstruct real appliance events.
7. **Long outages:** minutes with no usable observations or unresolved
   missing readings are flagged by `outage = 1`. A run of more than two
   consecutive missing minutes is not forward-filled.
8. **Source data:** the original raw CSV files are never modified.

The shared paths, selected homes, appliance channels, quality limits, gap
rules, cycle settings, split assignments, and model settings are centralized
in [`src/config.py`](src/config.py).

## Cleaning output

The pipeline produced:

- `outputs/house1_cleaned_1min.parquet`: primary compact output;
- `outputs/house1_cleaned_1min.csv`: human-readable output;
- `outputs/figures/house1_before_after_24h.png`;
- `outputs/figures/house1_cleaned_full_range.png`.

The large one-minute CSV and Parquet intermediates are not included in the
repository. Recreate them by running `python src/clean_house1.py` after
placing the raw REFIT files in `Raw_data/`.

The output contains 920,032 one-minute rows and 213,494 outage minutes
(23.21%). Remaining missing values are possible even after short-gap filling
and should be excluded from future energy and model calculations unless a
channel-specific rule says otherwise.

## Representative official-data comparison

A representative first-period comparison used Unix alignment rather than local
text timestamps. After applying a one-hour offset to the official Unix preview,
2,666 one-minute rows matched. The aggregate channel had a mean absolute
difference of 22.123 W in that preview. This was a quick sanity check, not a
complete comparison of every appliance channel or every period.

## Remaining concerns

- Raw/cleaned clock handling needs systematic validation across daylight
  saving transitions rather than a global one-hour assumption.
- The 100,000 W aggregate limit is a conservative sanity check, not a
  manufacturer-derived sensor threshold.
- Outage length and timing depend on Unix gaps and resampling rather than a
  direct hardware-outage flag.
- The overlap rule prefers Part 2, but overlapping raw values should also be
  compared to quantify whether the two iterations disagree.
- The final output should not be treated as a replacement for the official
  cleaned REFIT files.

## Sources and decisions adopted

- [Murray, Stankovic, and Stankovic (2017), REFIT dataset paper](https://www.nature.com/articles/sdata2016122):
  used for dataset context (household count, sampling resolution, and
  appliance-level measurements). The locally supplied files were audited
  independently rather than assuming every documented property applied to
  every row.
- [Official REFIT cleaned-data readme](https://pureportal.strath.ac.uk/files/62090183/CLEAN_READ_ME_081116.txt):
  used to map appliance channels and interpret the `Issues` flag, time
  handling, sensor limits, and zero-filled gaps. These informed the choice to
  use the house-specific washing-machine channels and not count flagged or
  missing target minutes as appliance-off time.
- [Official REFIT cleaned dataset page](https://pureportal.strath.ac.uk/en/datasets/refit-electrical-load-measurements-cleaned/):
  source description and dataset metadata.
