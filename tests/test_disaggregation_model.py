import sys
from pathlib import Path

import numpy as np
import pandas as pd


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import disaggregation_model as model  # noqa: E402


def test_add_features_creates_rolling_and_time_features() -> None:
    times = pd.date_range("2024-01-01", periods=80, freq="min")
    frame = pd.DataFrame(
        {
            "aggregate": np.linspace(200, 300, 80),
            "target": np.zeros(80),
            "issue_share": np.zeros(80),
            "house": np.ones(80),
        },
        index=times,
    )

    featured = model.add_features(frame)

    assert len(featured) == 21
    assert "aggregate_diff_5" in featured.columns
    assert "hour_sin" in featured.columns


def test_metrics_report_energy_and_active_f1() -> None:
    actual = np.array([0, 0, 100, 100])
    predicted = np.array([0, 50, 50, 100])

    measured = model.metrics(actual, predicted)

    assert measured["mae_w"] == 25.0
    assert measured["actual_energy_kwh"] == 0.0033
    assert measured["active_f1"] == 0.8


def test_hour_profile_uses_training_values_only() -> None:
    frame = pd.DataFrame(
        {"hour": [1, 1, 2], "target": [100, 300, 50]}
    )

    profile = model.fit_hour_profile(frame)

    assert profile.loc[1] == 200
    assert profile.loc[2] == 50


def test_resample_keeps_timeline_gaps_and_masks_issue_labels() -> None:
    times = pd.to_datetime(
        ["2024-01-01 00:00", "2024-01-01 00:01", "2024-01-01 00:02"]
    )
    frame = pd.DataFrame(
        {
            "Aggregate": [100.0, 110.0, 120.0],
            "Appliance1": [10.0, 20.0, 30.0],
            "Issues": [0.0, 1.0, 0.0],
        },
        index=times,
    )

    minute = model.resample_house(frame, "Appliance1")

    assert minute.loc[times[1], "aggregate"] == 110.0
    assert pd.isna(minute.loc[times[1], "target"])
    assert len(minute) == 3


def test_rolling_features_wait_for_complete_window_after_gap() -> None:
    times = pd.date_range("2024-01-01", periods=140, freq="min")
    frame = pd.DataFrame(
        {
            "aggregate": np.full(140, 200.0),
            "target": np.zeros(140),
            "issue_share": np.zeros(140),
            "house": np.ones(140),
        },
        index=times,
    )
    frame.loc[times[70], "aggregate"] = np.nan

    featured = model.add_features(frame)

    assert times[129] not in featured.index
    assert times[130] in featured.index


def test_cycle_day_selection_includes_a_detected_test_cycle() -> None:
    times = pd.date_range("2024-01-01", periods=2 * 24 * 60, freq="min")
    actual = np.zeros(len(times))
    cycle_start = 24 * 60 + 120
    actual[cycle_start : cycle_start + 15] = 100

    selected_day = model.select_cycle_day(times, actual)

    assert selected_day == pd.Timestamp("2024-01-02")
