import sys
from pathlib import Path

import pandas as pd


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import washing_machine_eda as washing  # noqa: E402


def test_find_cycles_filters_short_blips_and_merges_short_pause() -> None:
    times = pd.date_range("2024-01-01", periods=30, freq="min")
    power = pd.Series([100] * 12 + [0] * 3 + [100] * 15, index=times)

    cycles = washing.find_cycles(
        power,
        threshold_w=50,
        minimum_minutes=10,
        pause_minutes=5,
    )

    assert len(cycles) == 1
    assert cycles[0]["duration_minutes"] == 30


def test_short_cycle_is_rejected() -> None:
    times = pd.date_range("2024-01-01", periods=8, freq="min")
    power = pd.Series([100] * 8, index=times)

    cycles = washing.find_cycles(
        power,
        threshold_w=50,
        minimum_minutes=10,
        pause_minutes=5,
    )

    assert cycles == []


def test_missing_gap_does_not_merge_two_cycles() -> None:
    times = pd.date_range("2024-01-01", periods=30, freq="min")
    power = pd.Series([100] * 12 + [float("nan")] * 3 + [100] * 15, index=times)

    cycles = washing.find_cycles(
        power,
        threshold_w=50,
        minimum_minutes=10,
        pause_minutes=5,
    )

    assert len(cycles) == 2
    assert [cycle["duration_minutes"] for cycle in cycles] == [12, 15]


def test_threshold_sensitivity_is_reproducible() -> None:
    times = pd.date_range("2024-01-01", periods=20, freq="min")
    power = pd.DataFrame({"Appliance1": [100] * 20}, index=times)

    sensitivity = washing.threshold_sensitivity(power, "Appliance1", (50, 100, 200))

    assert sensitivity["threshold_w"].tolist() == [50, 100, 200]
