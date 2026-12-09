from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


from config import (
    CHUNK_SIZE,
    CLEANED_DATA_DIR,
    HISTOGRAM_BIN_WIDTH_W,
    OUTPUT_DIR,
    WASHING_ACTIVE_THRESHOLD_W,
    WASHING_MACHINE_CHANNELS,
    WASHING_MAXIMUM_PAUSE_MINUTES,
    WASHING_MINIMUM_CYCLE_MINUTES,
    WASHING_NEAR_ZERO_THRESHOLD_W,
    WASHING_THRESHOLD_SENSITIVITY_W,
)


HOUSE_CHANNELS = WASHING_MACHINE_CHANNELS
POWER_THRESHOLD_W = WASHING_ACTIVE_THRESHOLD_W
MINIMUM_CYCLE_MINUTES = WASHING_MINIMUM_CYCLE_MINUTES
MAX_INTERNAL_PAUSE_MINUTES = WASHING_MAXIMUM_PAUSE_MINUTES


def load_one_house(
    cleaned_dir: Path,
    house: int,
    channel: str,
) -> pd.DataFrame:
    path = cleaned_dir / f"CLEAN_House{house}.csv"
    frames = []

    for chunk in pd.read_csv(
        path,
        usecols=["Time", "Unix", "Aggregate", channel, "Issues"],
        chunksize=CHUNK_SIZE,
        low_memory=True,
    ):
        chunk["Time"] = pd.to_datetime(chunk["Time"], format="mixed", errors="coerce")
        for column in ("Unix", "Aggregate", channel, "Issues"):
            chunk[column] = pd.to_numeric(chunk[column], errors="coerce")

        chunk.loc[chunk["Issues"].fillna(0).eq(1), channel] = np.nan
        chunk.loc[chunk["Issues"].fillna(0).eq(1), "Aggregate"] = np.nan
        chunk["valid_for_eda"] = (
            chunk["Time"].notna()
            & chunk["Unix"].notna()
            & chunk["Aggregate"].notna()
            & chunk[channel].notna()
        )
        frames.append(chunk)

    frame = pd.concat(frames, ignore_index=True)
    frame = frame.sort_values("Time").drop_duplicates("Time")
    frame = frame.set_index("Time")
    return frame


def resample_to_one_minute(frame: pd.DataFrame, channel: str) -> pd.DataFrame:
    start = frame.index.min().floor("min")
    end = frame.index.max().ceil("min")
    minute_index = pd.date_range(start, end, freq="1min")

    minute = pd.DataFrame(index=minute_index)
    minute["Aggregate"] = frame["Aggregate"].resample("1min").mean()
    minute[channel] = frame[channel].resample("1min").mean()
    minute["issue_share"] = frame["Issues"].resample("1min").mean()
    minute["valid_share"] = frame["valid_for_eda"].resample("1min").mean()
    minute[channel] = minute[channel].where(minute["valid_share"].gt(0))
    minute = minute.reindex(minute_index)
    return minute


def merge_short_pauses(
    active: pd.Series,
    valid: pd.Series,
    pause_minutes: int,
) -> pd.Series:
    merged = active.copy()
    run_id = active.ne(active.shift()).cumsum()
    runs = list(active.groupby(run_id).groups.values())

    for position, indices in enumerate(runs):
        run = active.loc[indices]
        if (
            bool(run.iloc[0])
            or len(run) > pause_minutes
            or position == 0
            or position == len(runs) - 1
            or not valid.loc[indices].all()
        ):
            continue
        merged.loc[indices] = True

    return merged


def find_cycles(
    washer_power: pd.Series,
    threshold_w: int = POWER_THRESHOLD_W,
    minimum_minutes: int = MINIMUM_CYCLE_MINUTES,
    pause_minutes: int = MAX_INTERNAL_PAUSE_MINUTES,
) -> list[dict]:
    valid = washer_power.notna()
    active = washer_power.ge(threshold_w).fillna(False)
    active = merge_short_pauses(active, valid, pause_minutes)

    run_id = active.ne(active.shift()).cumsum()
    cycles = []

    for _, run_indices in active.groupby(run_id).groups.items():
        run = active.loc[run_indices]
        if not bool(run.iloc[0]):
            continue

        duration = len(run)
        if duration < minimum_minutes:
            continue

        power = washer_power.loc[run.index].dropna()
        start = run.index.min()
        end = run.index.max()
        cycles.append(
            {
                "start": start,
                "end": end,
                "duration_minutes": duration,
                "peak_w": float(power.max()),
                "mean_w": float(power.mean()),
                "energy_wh": float(power.sum() / 60),
            }
        )

    return cycles


def summarise_house(
    house: int,
    minute: pd.DataFrame,
    channel: str,
    threshold_w: int = POWER_THRESHOLD_W,
    minimum_minutes: int = MINIMUM_CYCLE_MINUTES,
    pause_minutes: int = MAX_INTERNAL_PAUSE_MINUTES,
) -> dict:
    power = minute[channel].copy()
    valid_power = power.dropna()
    cycles = find_cycles(power, threshold_w, minimum_minutes, pause_minutes)

    total_minutes = len(minute)
    observed_minutes = int(valid_power.notna().sum())

    by_hour = pd.DataFrame(
        {
            "hour": minute.index.hour,
            "power": power,
        }
    )
    by_hour = by_hour.groupby("hour")["power"].mean()

    by_day = pd.DataFrame(
        {
            "weekday": minute.index.day_name(),
            "power": power,
        }
    )
    by_day = by_day.groupby("weekday")["power"].mean()

    weekday_order = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday",
    ]
    by_day = by_day.reindex(weekday_order)

    return {
        "house": house,
        "channel": channel,
        "first_time": minute.index.min().isoformat(),
        "last_time": minute.index.max().isoformat(),
        "total_minutes": total_minutes,
        "observed_minutes": observed_minutes,
        "observed_hours": round(observed_minutes / 60, 2),
        "observed_days": round(observed_minutes / (24 * 60), 2),
        "observed_share": round(observed_minutes / total_minutes, 6),
        "unobserved_share": round(1 - observed_minutes / total_minutes, 6),
        "issue_minute_share": round(float(minute["issue_share"].gt(0).mean()), 6),
        "zero_or_near_zero_share": round(
            float(valid_power.le(WASHING_NEAR_ZERO_THRESHOLD_W).mean()), 6
        ),
        "cycle_count": len(cycles),
        "cycles_per_observed_day": round(
            len(cycles) / max(observed_minutes / (24 * 60), 1 / (24 * 60)),
            4,
        ),
        "mean_cycle_duration_minutes": (
            round(float(np.mean([cycle["duration_minutes"] for cycle in cycles])), 2)
            if cycles
            else None
        ),
        "mean_cycle_peak_w": (
            round(float(np.mean([cycle["peak_w"] for cycle in cycles])), 2)
            if cycles
            else None
        ),
        "mean_cycle_energy_wh": (
            round(float(np.mean([cycle["energy_wh"] for cycle in cycles])), 2)
            if cycles
            else None
        ),
        "cycles": cycles,
        "hour_profile": by_hour.round(2).to_dict(),
        "day_profile": by_day.round(2).to_dict(),
    }


def threshold_sensitivity(
    minute: pd.DataFrame,
    channel: str,
    thresholds: tuple[int, ...] = WASHING_THRESHOLD_SENSITIVITY_W,
) -> pd.DataFrame:
    rows = []
    for threshold in thresholds:
        cycles = find_cycles(
            minute[channel],
            threshold_w=threshold,
            minimum_minutes=MINIMUM_CYCLE_MINUTES,
            pause_minutes=MAX_INTERNAL_PAUSE_MINUTES,
        )
        rows.append(
            {
                "threshold_w": threshold,
                "cycle_count": len(cycles),
                "mean_duration_minutes": (
                    round(float(np.mean([cycle["duration_minutes"] for cycle in cycles])), 2)
                    if cycles
                    else None
                ),
            }
        )
    return pd.DataFrame(rows)


def save_eda_plots(
    house_results: dict[int, dict],
    minutes: dict[int, pd.DataFrame],
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(2, 2, figsize=(13, 8), sharex=True, sharey=True)
    for ax, (house, minute) in zip(axes.flat, minutes.items()):
        channel = HOUSE_CHANNELS[house]
        nonzero_power = minute[channel].loc[minute[channel].gt(0)].dropna()
        ax.hist(
            nonzero_power,
            bins=np.arange(
                0,
                4_000 + HISTOGRAM_BIN_WIDTH_W,
                HISTOGRAM_BIN_WIDTH_W,
            ),
            color="steelblue",
        )
        ax.axvline(
            POWER_THRESHOLD_W,
            color="red",
            linestyle="--",
            label=f"{POWER_THRESHOLD_W} W active threshold",
        )
        ax.set_title(f"House {house}: non-zero washing-machine readings")
        ax.set_ylabel("Minute count")
        ax.grid(axis="y", alpha=0.2)
    for ax in axes[-1, :]:
        ax.set_xlabel("Power (W)")
    axes[0, 0].legend()
    fig.suptitle("Non-zero washing-machine power distributions")
    fig.tight_layout()
    fig.savefig(output_dir / "washing_nonzero_power_histogram.png", dpi=150)
    plt.close(fig)

    representative_house = 1
    representative = minutes[representative_house]
    channel = HOUSE_CHANNELS[representative_house]

    cycles = house_results[representative_house]["cycles"]
    if cycles:
        longest = max(cycles, key=lambda cycle: cycle["duration_minutes"])
        sample_start = longest["start"].normalize()
        sample_end = sample_start + pd.Timedelta(days=1)
    else:
        sample_start = representative.index.min().normalize()
        sample_end = sample_start + pd.Timedelta(days=1)

    day = representative.loc[
        (representative.index >= sample_start)
        & (representative.index < sample_end)
    ]

    fig, axes = plt.subplots(2, 1, figsize=(14, 8), sharex=True)
    axes[0].plot(day.index, day["Aggregate"], linewidth=0.8)
    axes[0].set_title("House 1 representative 24-hour aggregate power")
    axes[0].set_ylabel("Aggregate (W)")
    axes[0].grid(alpha=0.2)

    axes[1].plot(day.index, day[channel], linewidth=0.8)
    axes[1].axhline(POWER_THRESHOLD_W, color="red", linestyle="--", label="50 W threshold")
    axes[1].set_title("House 1 representative 24-hour washing-machine power")
    axes[1].set_ylabel("Washing machine (W)")
    axes[1].set_xlabel("Local Time")
    axes[1].legend()
    axes[1].grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output_dir / "washing_24h_trace.png", dpi=150)
    plt.close(fig)

    if cycles:
        longest = max(cycles, key=lambda cycle: cycle["duration_minutes"])
        cycle_start = longest["start"] - pd.Timedelta(minutes=15)
        cycle_end = longest["end"] + pd.Timedelta(minutes=15)
        cycle = minutes[representative_house].loc[cycle_start:cycle_end]

        fig, ax = plt.subplots(figsize=(13, 5))
        ax.plot(cycle.index, cycle[channel], linewidth=1.5)
        ax.axhline(POWER_THRESHOLD_W, color="red", linestyle="--", label="50 W threshold")
        ax.set_title("House 1 detected washing-machine cycle")
        ax.set_xlabel("Local Time")
        ax.set_ylabel("Power (W)")
        ax.legend()
        ax.grid(alpha=0.2)
        fig.tight_layout()
        fig.savefig(output_dir / "washing_detected_cycle.png", dpi=150)
        plt.close(fig)

    characteristics = []
    for house, result in house_results.items():
        for cycle in result["cycles"]:
            characteristics.append(
                {
                    "house": house,
                    "energy_wh": cycle["energy_wh"],
                    "duration_minutes": cycle["duration_minutes"],
                    "peak_w": cycle["peak_w"],
                }
            )

    cycle_frame = pd.DataFrame(characteristics)
    if not cycle_frame.empty:
        fig, ax = plt.subplots(figsize=(9, 5))
        cycle_frame.boxplot(column="energy_wh", by="house", ax=ax)
        ax.set_title("Detected cycle energy by house")
        ax.set_ylabel("Energy per cycle (Wh)")
        ax.set_xlabel("House")
        fig.suptitle("")
        fig.tight_layout()
        fig.savefig(output_dir / "washing_cross_house_energy.png", dpi=150)
        plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Explore washing-machine use in REFIT.")
    parser.add_argument("--cleaned-dir", type=Path, default=CLEANED_DATA_DIR)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    minutes = {}
    results = {}
    sensitivity = {}

    for house, channel in HOUSE_CHANNELS.items():
        frame = load_one_house(args.cleaned_dir, house, channel)
        minute = resample_to_one_minute(frame, channel)
        minutes[house] = minute
        results[house] = summarise_house(house, minute, channel)
        sensitivity[house] = threshold_sensitivity(minute, channel)

    availability = pd.DataFrame(
        [
            {key: value for key, value in result.items()
             if key not in ("cycles", "hour_profile", "day_profile")}
            for result in results.values()
        ]
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    availability.to_csv(args.output_dir / "washing_availability.csv", index=False)
    for house, result in results.items():
        pd.DataFrame(result["hour_profile"].items(), columns=["hour", "mean_power_w"]).to_csv(
            args.output_dir / f"washing_house{house}_hour_profile.csv",
            index=False,
        )
        pd.DataFrame(result["day_profile"].items(), columns=["weekday", "mean_power_w"]).to_csv(
            args.output_dir / f"washing_house{house}_weekday_profile.csv",
            index=False,
        )
        sensitivity[house].to_csv(
            args.output_dir / f"washing_house{house}_threshold_sensitivity.csv",
            index=False,
        )

    save_eda_plots(results, minutes, args.output_dir / "figures")
    (args.output_dir / "washing_results.json").write_text(
        json.dumps(results, indent=2, default=str) + "\n"
    )
    print(availability.to_string(index=False))


if __name__ == "__main__":
    main()
