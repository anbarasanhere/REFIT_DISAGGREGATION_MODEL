# audit the raw REFIT House 1 data to identify data quality 
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from config import (
    AGGREGATE_LIMIT_W,
    APPLIANCE_LIMIT_W,
    CHUNK_SIZE,
    CLEANED_DATA_DIR,
    POWER_COLUMNS,
    RAW_DATA_DIR,
    OUTPUT_DIR,
    EXPECTED_INTERVAL_RANGE_SECONDS,
    LONG_INTERVAL_THRESHOLD_SECONDS,
    NOMINAL_INTERVAL_SECONDS,
    TIMESTAMP_TOLERANCE_SECONDS,
)


def audit_file(path: Path) -> dict:
    stats = {
        "file": path.name,
        "rows": 0,
        "unparseable_time": 0,
        "unparseable_unix": 0,
        "unix_time_mismatches": 0,
        "negative_power": 0,
        "appliance_above_4000w": 0,
        "aggregate_above_100000w": 0,
        "out_of_order_unix": 0,
        "duplicate_unix_including_adjacent": 0,
        "adjacent_duplicate_pairs_with_power_difference": 0,
        "adjacent_duplicate_power_differences_by_channel": {
            column: 0 for column in POWER_COLUMNS
        },
        "missing": {column: 0 for column in ["Time", "Unix", *POWER_COLUMNS]},
        "interval_counts": {},
        "first_time": None,
        "last_time": None,
        "first_unix": None,
        "last_unix": None,
        "longest_gap_seconds": 0,
        "longest_gap_start": None,
        "longest_gap_end": None,
    }

    previous_unix = None
    previous_power = None
    first_time = None
    last_time = None
    interval_counts = {}

    for chunk in pd.read_csv(
        path,
        usecols=["Time", "Unix", *POWER_COLUMNS],
        chunksize=CHUNK_SIZE,
    ):
        stats["rows"] += len(chunk)

        for column in ["Time", "Unix", *POWER_COLUMNS]:
            stats["missing"][column] += int(chunk[column].isna().sum())

        parsed_time = pd.to_datetime(chunk["Time"], format="mixed", errors="coerce")
        stats["unparseable_time"] += int(parsed_time.isna().sum())
        if first_time is None:
            valid_times = parsed_time.dropna()
            if not valid_times.empty:
                first_time = valid_times.iloc[0]
        valid_times = parsed_time.dropna()
        if not valid_times.empty:
            last_time = valid_times.iloc[-1]

        unix = pd.to_numeric(chunk["Unix"], errors="coerce")
        stats["unparseable_unix"] += int(unix.isna().sum())

        unix_valid = unix.dropna()
        if stats["first_unix"] is None and not unix_valid.empty:
            stats["first_unix"] = int(unix_valid.iloc[0])
        if not unix_valid.empty:
            stats["last_unix"] = int(unix_valid.iloc[-1])

        paired = parsed_time.notna() & unix.notna()
        unix_to_time = pd.to_datetime(
            unix[paired], unit="s", utc=True
        ).dt.tz_localize(None)
        time_naive = parsed_time[paired].dt.tz_localize(None)
        mismatch = (
            (unix_to_time.dt.tz_localize(None) - time_naive).abs()
            > pd.Timedelta(seconds=TIMESTAMP_TOLERANCE_SECONDS)
        )
        stats["unix_time_mismatches"] += int(mismatch.sum())

        power = chunk[POWER_COLUMNS].apply(pd.to_numeric, errors="coerce")
        stats["negative_power"] += int((power < 0).sum().sum())
        stats["appliance_above_4000w"] += int(
            (power[[f"Appliance{i}" for i in range(1, 10)]] > APPLIANCE_LIMIT_W)
            .sum()
            .sum()
        )
        stats["aggregate_above_100000w"] += int(
            (power["Aggregate"] > AGGREGATE_LIMIT_W).sum()
        )

        unix_values = unix.to_numpy(dtype="float64", na_value=np.nan)
        valid_mask = np.isfinite(unix_values)
        valid_values = unix_values[valid_mask].astype("int64")
        if len(valid_values):
            valid_power = power.to_numpy(dtype="float64")[valid_mask]
            combined = valid_values
            combined_power = valid_power
            if previous_unix is not None:
                combined = np.insert(combined, 0, previous_unix)
                combined_power = np.vstack((previous_power, valid_power))

            deltas = np.diff(combined)
            stats["out_of_order_unix"] += int((deltas < 0).sum())
            duplicate_pairs = deltas == 0
            stats["duplicate_unix_including_adjacent"] += int(duplicate_pairs.sum())

            if duplicate_pairs.any():
                previous_values = combined_power[:-1][duplicate_pairs]
                current_values = combined_power[1:][duplicate_pairs]
                same_values = (previous_values == current_values) | (
                    np.isnan(previous_values) & np.isnan(current_values)
                )
                different_values = ~same_values
                stats["adjacent_duplicate_pairs_with_power_difference"] += int(
                    different_values.any(axis=1).sum()
                )
                for column_index, column in enumerate(POWER_COLUMNS):
                    stats["adjacent_duplicate_power_differences_by_channel"][
                        column
                    ] += int(different_values[:, column_index].sum())

            positive_deltas = deltas[deltas > 0]
            if len(positive_deltas):
                unique, counts = np.unique(positive_deltas, return_counts=True)
                for seconds, count in zip(unique.tolist(), counts.tolist()):
                    interval_counts[seconds] = interval_counts.get(seconds, 0) + count

                longest_position = int(np.argmax(deltas))
                longest_delta = int(deltas[longest_position])
                if longest_delta > stats["longest_gap_seconds"]:
                    end_index = longest_position + 1
                    stats["longest_gap_seconds"] = longest_delta
                    stats["longest_gap_start"] = int(combined[end_index - 1])
                    stats["longest_gap_end"] = int(combined[end_index])

            previous_unix = int(valid_values[-1])
            previous_power = valid_power[-1].copy()

    if interval_counts:
        total_intervals = sum(interval_counts.values())
        popular = sorted(interval_counts.items(), key=lambda item: (-item[1], item[0]))
        exactly_8_seconds = interval_counts.get(8, 0)
        within_6_to_8_seconds = sum(
            count
            for seconds, count in interval_counts.items()
            if EXPECTED_INTERVAL_RANGE_SECONDS[0]
            <= seconds
            <= EXPECTED_INTERVAL_RANGE_SECONDS[1]
        )
        over_20_seconds = sum(
            count
            for seconds, count in interval_counts.items()
            if seconds > LONG_INTERVAL_THRESHOLD_SECONDS
        )
        nominal_interval_count = interval_counts.get(NOMINAL_INTERVAL_SECONDS, 0)
        stats["interval_counts"] = {
            "number_of_intervals": total_intervals,
            "most_common_seconds": popular[0][0],
            "most_common_count": popular[0][1],
            "most_common_share": round(popular[0][1] / total_intervals, 6),
            "at_nominal_interval_seconds_count": nominal_interval_count,
            "at_nominal_interval_seconds_share": round(
                nominal_interval_count / total_intervals, 6
            ),
            "within_expected_interval_range_count": within_6_to_8_seconds,
            "within_expected_interval_range_share": round(
                within_6_to_8_seconds / total_intervals, 6
            ),
            "over_long_interval_threshold_count": over_20_seconds,
            "over_long_interval_threshold_share": round(
                over_20_seconds / total_intervals, 6
            ),
            "interval_seconds_at_or_below_20_count": sum(
                count for seconds, count in interval_counts.items() if seconds <= 20
            ),
        }

    stats["first_time"] = None if first_time is None else first_time.isoformat()
    stats["last_time"] = None if last_time is None else last_time.isoformat()
    stats["missing"] = {
        column: {"count": count, "share": round(count / stats["rows"], 6) if stats["rows"] else 0}
        for column, count in stats["missing"].items()
    }
    return stats


def summarize_part_overlap(part1: pd.DataFrame, part2: pd.DataFrame) -> dict:
    unix1 = np.sort(part1["Unix"].dropna().astype("int64").to_numpy())
    unix2 = np.sort(part2["Unix"].dropna().astype("int64").to_numpy())
    unique1 = np.unique(unix1)
    unique2 = np.unique(unix2)
    intersection = np.intersect1d(unique1, unique2, assume_unique=True)
    return {
        "part1_unique_unix": len(unique1),
        "part2_unique_unix": len(unique2),
        "exact_unix_intersection": len(intersection),
        "part1_min_unix": int(unique1[0]) if len(unique1) else None,
        "part1_max_unix": int(unique1[-1]) if len(unique1) else None,
        "part2_min_unix": int(unique2[0]) if len(unique2) else None,
        "part2_max_unix": int(unique2[-1]) if len(unique2) else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Audit raw House 1 files without modifying them."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=RAW_DATA_DIR,
    )
    parser.add_argument(
        "--cleaned",
        type=Path,
        default=CLEANED_DATA_DIR / "CLEAN_House1.csv",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=OUTPUT_DIR / "house1_raw_audit.json",
    )
    args = parser.parse_args()

    part1_path = args.raw_dir / "RAW_House1_Part1.csv"
    part2_path = args.raw_dir / "RAW_House1_Part2.csv"

    part1 = audit_file(part1_path)
    part2 = audit_file(part2_path)

    unix_frames = []
    for path in (part1_path, part2_path):
        unix_frames.append(
            pd.read_csv(path, usecols=["Unix"], dtype={"Unix": "Int64"})
        )
    overlap = summarize_part_overlap(unix_frames[0], unix_frames[1])

    cleaned = pd.read_csv(
        args.cleaned,
        usecols=["Time", "Unix", "Aggregate", "Appliance5"],
        nrows=100_000,
    )
    cleaned_summary = {
        "preview_rows": len(cleaned),
        "first_time": cleaned["Time"].iloc[0] if not cleaned.empty else None,
        "last_time": cleaned["Time"].iloc[-1] if not cleaned.empty else None,
        "first_unix": int(cleaned["Unix"].iloc[0]) if not cleaned.empty else None,
        "last_unix": int(cleaned["Unix"].iloc[-1]) if not cleaned.empty else None,
    }

    result = {
        "scope": "raw House 1 data-quality audit",
        "raw_files": [part1_path.name, part2_path.name],
        "part1": part1,
        "part2": part2,
        "part_overlap": overlap,
        "cleaned_house1_preview": cleaned_summary,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
