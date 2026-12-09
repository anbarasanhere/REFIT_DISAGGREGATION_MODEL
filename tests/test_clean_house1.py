from pathlib import Path
import sys

import pandas as pd


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import clean_house1  # noqa: E402


def test_prepare_part_sets_invalid_power_to_missing() -> None:
    raw = pd.DataFrame(
        {
            "Unix": [100, 100, 101],
            "Aggregate": [500, 501, -1],
            "Appliance1": [10, 5001, 20],
            "Appliance2": [0, 0, 0],
            "Appliance3": [0, 0, 0],
            "Appliance4": [0, 0, 0],
            "Appliance5": [0, 0, 0],
            "Appliance6": [0, 0, 0],
            "Appliance7": [0, 0, 0],
            "Appliance8": [0, 0, 0],
            "Appliance9": [0, 0, 0],
        }
    )

    prepared = clean_house1.prepare_part(raw)

    assert len(prepared) == 2
    assert prepared.loc[100, "Aggregate"] == 500.5
    assert pd.isna(prepared.loc[101, "Aggregate"])
    assert prepared.loc[100, "Appliance1"] == 10.0


def test_combine_parts_prefers_part2_in_overlap() -> None:
    part1 = pd.DataFrame(
        {"Aggregate": [100.0, 200.0]},
        index=pd.Index([100, 101], name="Unix"),
    )
    part2 = pd.DataFrame(
        {
            "Aggregate": [999.0],
        },
        index=pd.Index([101], name="Unix"),
    )
    part1["_source"] = 1
    part2["_source"] = 2

    combined = clean_house1.combine_parts(part1, part2)

    assert combined.loc[101, "Aggregate"] == 999.0


def test_resample_flags_long_outage() -> None:
    combined = pd.DataFrame(
        {"Aggregate": [100.0, 100.0], "Appliance1": [10.0, 10.0]},
        index=pd.Index([0, 300], name="Unix"),
    )
    for column in clean_house1.POWER_COLUMNS:
        if column not in combined:
            combined[column] = 0.0

    cleaned = clean_house1.resample_to_minutes(combined, short_gap_minutes=2)

    assert len(cleaned) == 6
    assert cleaned.loc[cleaned["Unix"] == 180, "outage"].iloc[0] == 1
