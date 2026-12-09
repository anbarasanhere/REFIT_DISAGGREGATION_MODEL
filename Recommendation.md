# Utility Recommendation: Washing-Machine Energy Insights

## Recommendation

Pilot an opt-in **washing-at-off-peak-hours insight**: show participating
customers an estimate of washing energy and a lower-cost practical time to run
their next wash. Keep it as decision support; do not claim to identify or
control a particular cycle.

The evidence is preliminary. On held-out House 17, the model estimated
59.6019 kWh against 55.2538 kWh actual (7.9% energy error), but active-load
F1 was only 0.2329. This four-home sample cannot establish utility-wide
performance.

## How to evaluate the pilot

- **Metric:** change in the share of washing energy occurring in declared
  peak hours; also monitor kWh per observed wash day.
- **Design:** randomize consenting households to message and control groups.
- **Controls:** season, holidays, household size, occupancy, tariff changes,
  and appliance replacement.
- **Success threshold:** at least a 5-percentage-point reduction in peak-hour
  washing share, with a 95% confidence interval excluding zero.
- **Illustrative scale:** assuming a home-level standard deviation of 15
  percentage points, 80% power, and a two-sided 5% significance level, a
  simple two-group calculation needs about 142 completed homes per arm to
  detect a 5-point change. This is not estimated from REFIT; use pilot
  baseline variability and allow for attrition before setting the final
  sample size.
- **Guardrails:** track opt-outs and complaints, and compare results with
  actual meter data rather than model output alone.

## Appropriate use and limitations

The current approach may support broad usage-pattern research and approximate
energy estimates shown with uncertainty. It is not suitable for billing,
enforcement, real-time control, or confident single-cycle claims in unseen
homes. Other loads overlap with washing-machine signatures, low-power phases
can be hidden, and the aggregate meter and appliance timestamps are imperfect.
Missing and zero-filled periods can also look like appliance-off time.

The model was trained on two homes and tested on one; household, appliance,
and behavior differences limit generalization. A larger labeled study should
inspect more overlap and failure cases before any customer-facing rollout.

For 15- or 30-minute readings, a one-to-two-hour wash is represented by only a
few averages. Start/stop edges, peaks, and phase changes are lost, so
per-cycle detection and load separation become harder. Daily or weekly energy
patterns are more realistic targets than real-time or per-cycle estimates.

UK-to-India transfer is untested. Appliance mixes, machine types, water
heating, power quality, outages, tariffs, and smart-meter coverage may differ;
validate these risks with local labeled data before adapting the model.

## Sources and interpretation

- [Murray, Stankovic, and Stankovic (2017), REFIT dataset paper](https://www.nature.com/articles/sdata2016122):
  used for dataset context. This analysis is limited to four selected REFIT
  homes.
- [Official REFIT cleaned-data readme](https://pureportal.strath.ac.uk/files/62090183/CLEAN_READ_ME_081116.txt):
  used for house-specific appliance mapping and quality caveats.

The UK-to-India points above are transfer risks to test, not validated
findings about Indian households; no Indian meter data were used.
