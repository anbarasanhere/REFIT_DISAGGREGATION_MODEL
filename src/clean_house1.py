from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from config import (
    AGGREGATE_LIMIT_W,
    APPLIANCE_LIMIT_W,
    CHUNK_SIZE,
    CLEAN_SHORT_GAP_MINUTES,
    OUTPUT_DIR,
    POWER_COLUMNS,
    RAW_DATA_DIR,
)


def read_raw_part(path: Path) -> pd.DataFrame:
    frames = []
    for chunk in pd.read_csv(
        path,
        usecols=["Unix", *POWER_COLUMNS],
        chunksize=CHUNK_SIZE,
    ):
        chunk["Unix"] = pd.to_numeric(chunk["Unix"], errors="coerce")
        chunk = chunk.dropna(subset=["Unix"]).copy()
        chunk["Unix"] = chunk["Unix"].astype("int64")
        frames.append(chunk)

    return pd.concat(frames, ignore_index=True)


def prepare_part(raw: pd.DataFrame) -> pd.DataFrame:
    prepared = raw.copy()
    prepared[POWER_COLUMNS] = prepared[POWER_COLUMNS].apply(
        pd.to_numeric, errors="coerce"
    )

    prepared.loc[prepared["Aggregate"] < 0, "Aggregate"] = pd.NA
    prepared.loc[prepared["Aggregate"] > AGGREGATE_LIMIT_W, "Aggregate"] = pd.NA

    appliance_columns = [column for column in POWER_COLUMNS if column.startswith("Appliance")]
    for column in appliance_columns:
        prepared.loc[prepared[column] < 0, column] = pd.NA
        prepared.loc[prepared[column] > APPLIANCE_LIMIT_W, column] = pd.NA

    duplicate_means = prepared.groupby("Unix", sort=True)[POWER_COLUMNS].mean()
    return duplicate_means


def combine_parts(part1: pd.DataFrame, part2: pd.DataFrame) -> pd.DataFrame:
    part1 = part1.copy()
    part2 = part2.copy()
    part1["_source"] = 1
    part2["_source"] = 2

    combined = pd.concat([part1, part2], axis=0)
    combined = combined.sort_index()

    latest_source = combined["_source"].groupby(level=0).max()
    combined = combined[
        combined["_source"].eq(
            combined.index.to_series().map(latest_source).to_numpy()
        )
    ].drop(columns="_source")

    return combined.sort_index()


def unix_to_datetime(unix_values: pd.Index) -> pd.DatetimeIndex:
    return pd.to_datetime(unix_values.astype("int64"), unit="s", utc=True)


def resample_to_minutes(
    combined: pd.DataFrame,
    short_gap_minutes: int = CLEAN_SHORT_GAP_MINUTES,
) -> pd.DataFrame:
    timestamps = unix_to_datetime(combined.index)
    minute_index = pd.date_range(
        timestamps.min().floor("min"),
        timestamps.max().ceil("min"),
        freq="1min",
        tz="UTC",
    )

    observations = combined.copy()
    observations.index = timestamps
    minute_means = observations.resample("1min").mean()
    minute_means = minute_means.reindex(minute_index)
    raw_counts = observations.resample("1min").size().reindex(minute_index)

    zero_observation = raw_counts.eq(0)
    zero_run = zero_observation.groupby(raw_counts.ne(0).cumsum()).cumsum()
    outage = zero_run.gt(short_gap_minutes)

    filled = minute_means.mask(outage)
    filled_before = filled.copy()
    filled = filled.ffill(limit=short_gap_minutes)
    unresolved_missing = filled.isna().any(axis=1)
    outage = outage | unresolved_missing
    filled_short_gap = (
        filled_before.isna()
        & filled.notna()
    ).any(axis=1)

    result = filled.copy()
    result.insert(0, "Unix", result.index.view("int64") // 1_000_000_000)
    result["outage"] = outage.astype("int8")
    result["filled_short_gap"] = filled_short_gap.astype("int8")
    result[POWER_COLUMNS] = filled

    return result


def save_before_after_plots(
    raw_before: pd.DataFrame,
    cleaned: pd.DataFrame,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    raw = raw_before.copy()
    raw.index = unix_to_datetime(raw.index)

    cleaned_plot = cleaned.copy()
    cleaned_plot.index = pd.to_datetime(cleaned["Unix"], unit="s", utc=True)

    channel_names = ["Aggregate", "Appliance4", "Appliance5"]
    start = raw.index.min()
    end = start + pd.Timedelta(hours=24)

    raw_day = raw.loc[(raw.index >= start) & (raw.index < end), channel_names]
    cleaned_day = cleaned_plot.loc[
        (cleaned_plot.index >= start) & (cleaned_plot.index < end), channel_names
    ]

    fig, axes = plt.subplots(2, 1, figsize=(13, 8), sharex=True)
    raw_day.plot(ax=axes[0], linewidth=0.8)
    cleaned_day.plot(ax=axes[1], linewidth=0.8)
    axes[0].set_title("House 1 raw readings: first representative 24 hours")
    axes[1].set_title("House 1 cleaned 1-minute readings: first representative 24 hours")
    axes[0].set_ylabel("Power (W)")
    axes[1].set_ylabel("Power (W)")
    axes[1].set_xlabel("UTC time")
    axes[0].grid(alpha=0.2)
    axes[1].grid(alpha=0.2)

    outage_day = cleaned_plot.loc[
        (cleaned_plot.index >= start) & (cleaned_plot.index < end), "outage"
    ]
    outage_mask = outage_day.eq(1)
    outage_runs = outage_mask.ne(outage_mask.shift()).cumsum()
    for _, run in outage_mask.groupby(outage_runs):
        if bool(run.iloc[0]):
            axes[1].axvspan(
                run.index.min(),
                run.index.max() + pd.Timedelta(minutes=1),
                color="red",
                alpha=0.12,
                label="outage",
            )

    fig.tight_layout()
    fig.savefig(output_dir / "house1_before_after_24h.png", dpi=150)
    plt.close(fig)

    fig, axes = plt.subplots(3, 1, figsize=(13, 10), sharex=True)
    for ax, channel in zip(axes, channel_names):
        cleaned_plot[channel].plot(ax=ax, linewidth=0.4)
        ax.set_title(f"House 1 cleaned {channel}")
        ax.set_ylabel("Power (W)")
        ax.grid(alpha=0.2)
    axes[-1].set_xlabel("UTC time")
    fig.tight_layout()
    fig.savefig(output_dir / "house1_cleaned_full_range.png", dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Clean raw House 1 and create a 1-minute data file."
    )
    parser.add_argument("--raw-dir", type=Path, default=RAW_DATA_DIR)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    parser.add_argument(
        "--short-gap-minutes",
        type=int,
        default=CLEAN_SHORT_GAP_MINUTES,
    )
    args = parser.parse_args()

    part1 = prepare_part(read_raw_part(args.raw_dir / "RAW_House1_Part1.csv"))
    part2 = prepare_part(read_raw_part(args.raw_dir / "RAW_House1_Part2.csv"))

    combined = combine_parts(part1, part2)
    cleaned = resample_to_minutes(combined, args.short_gap_minutes)

    args.output_dir.mkdir(parents=True, exist_ok=True)
    cleaned.to_parquet(args.output_dir / "house1_cleaned_1min.parquet", index=False)
    cleaned.to_csv(args.output_dir / "house1_cleaned_1min.csv", index=False)

    save_before_after_plots(combined, cleaned, args.output_dir / "figures")

    print(
        f"Combined unique Unix readings: {len(combined):,}\n"
        f"One-minute rows: {len(cleaned):,}\n"
        f"Outage-minutes: {int(cleaned['outage'].sum()):,}\n"
        f"Saved: {args.output_dir / 'house1_cleaned_1min.parquet'}"
    )


if __name__ == "__main__":
    main()
