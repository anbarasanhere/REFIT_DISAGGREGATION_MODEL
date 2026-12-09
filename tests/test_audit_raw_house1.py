import sys
from pathlib import Path

import pandas as pd


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import audit_raw_house1 as audit  # noqa: E402


def test_audit_counts_duplicate_pairs_with_different_power(tmp_path: Path) -> None:
    times = pd.to_datetime(
        ["2024-01-01 00:00:00", "2024-01-01 00:00:00", "2024-01-01 00:00:02"]
    )
    frame = pd.DataFrame(
        {
            "Time": times.astype(str),
            "Unix": [1704067200, 1704067200, 1704067202],
            "Aggregate": [100, 100, 120],
            **{
                f"Appliance{number}": [0, 0, 0]
                for number in range(1, 10)
            },
        }
    )
    frame.loc[1, "Appliance5"] = 75
    path = tmp_path / "raw.csv"
    frame.to_csv(path, index=False)

    result = audit.audit_file(path)

    assert result["duplicate_unix_including_adjacent"] == 1
    assert result["adjacent_duplicate_pairs_with_power_difference"] == 1
    assert result["adjacent_duplicate_power_differences_by_channel"]["Appliance5"] == 1
