from __future__ import annotations

import argparse
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.metrics import f1_score, precision_score, recall_score

from config import (
    CHUNK_SIZE,
    CLEANED_DATA_DIR,
    MODEL_L2_REGULARIZATION,
    MODEL_LEARNING_RATE,
    MODEL_MAX_ITERATIONS,
    MODEL_MAX_LEAF_NODES,
    OUTPUT_DIR,
    ROLLING_WINDOWS_MINUTES,
    ROLLING_STD_WINDOWS_MINUTES,
    DIFFERENCE_LAGS_MINUTES,
    RANDOM_SEED,
    TEST_HOUSES,
    TRAIN_HOUSES,
    VALIDATION_HOUSES,
    WASHING_ACTIVE_THRESHOLD_W,
    WASHING_MACHINE_CHANNELS,
    WASHING_MAXIMUM_PAUSE_MINUTES,
    WASHING_MINIMUM_CYCLE_MINUTES,
)
from washing_machine_eda import find_cycles


HOUSE_CHANNELS = WASHING_MACHINE_CHANNELS


def load_house(
    cleaned_dir: Path,
    house: int,
    channel: str,
) -> pd.DataFrame:
    path = cleaned_dir / f"CLEAN_House{house}.csv"
    frames = []

    usecols = ["Time", "Unix", "Aggregate", channel, "Issues"]
    for chunk in pd.read_csv(
        path,
        usecols=usecols,
        chunksize=CHUNK_SIZE,
        low_memory=True,
    ):
        chunk["Time"] = pd.to_datetime(
            chunk["Time"], format="mixed", errors="coerce"
        )
        for column in ("Unix", "Aggregate", channel, "Issues"):
            chunk[column] = pd.to_numeric(chunk[column], errors="coerce")

        chunk.loc[chunk["Issues"].fillna(0).eq(1), channel] = np.nan
        frames.append(chunk)

    frame = pd.concat(frames, ignore_index=True)
    frame = frame.dropna(subset=["Time", "Unix"])
    frame = frame.sort_values("Time").drop_duplicates("Time")
    frame = frame.set_index("Time")
    return frame


def resample_house(frame: pd.DataFrame, channel: str) -> pd.DataFrame:
    start = frame.index.min().floor("min")
    end = frame.index.max().ceil("min")
    minute_index = pd.date_range(start, end, freq="1min")

    minute = pd.DataFrame(index=minute_index)
    minute["aggregate"] = frame["Aggregate"].resample("1min").mean()
    minute["target"] = frame[channel].resample("1min").mean()
    minute["issue_share"] = frame["Issues"].resample("1min").mean()

    issue_minutes = minute["issue_share"].gt(0)
    minute.loc[issue_minutes, "target"] = np.nan
    return minute


def add_features(minute: pd.DataFrame) -> pd.DataFrame:
    features = minute.copy()
    for window in ROLLING_WINDOWS_MINUTES:
        features[f"aggregate_roll_mean_{window}"] = (
            features["aggregate"].rolling(window).mean()
        )
        if window in ROLLING_STD_WINDOWS_MINUTES:
            features[f"aggregate_roll_std_{window}"] = (
                features["aggregate"].rolling(window).std()
            )
    for lag in DIFFERENCE_LAGS_MINUTES:
        features[f"aggregate_diff_{lag}"] = features["aggregate"].diff(lag)
    features["hour"] = features.index.hour
    features["hour_sin"] = np.sin(2 * np.pi * features["hour"] / 24)
    features["hour_cos"] = np.cos(2 * np.pi * features["hour"] / 24)
    features["weekday"] = features.index.weekday
    features = features.dropna(subset=[*feature_columns(), "target"])
    return features


def feature_columns() -> list[str]:
    rolling_columns = []
    for window in ROLLING_WINDOWS_MINUTES:
        rolling_columns.append(f"aggregate_roll_mean_{window}")
        if window in ROLLING_STD_WINDOWS_MINUTES:
            rolling_columns.append(f"aggregate_roll_std_{window}")
    difference_columns = [
        f"aggregate_diff_{lag}" for lag in DIFFERENCE_LAGS_MINUTES
    ]
    return [
        "aggregate",
        *rolling_columns,
        *difference_columns,
        "hour_sin",
        "hour_cos",
        "weekday",
    ]


def prepare_split(
    cleaned_dir: Path,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    train_frames = []
    validation_frames = []
    test_frames = []

    for house, channel in HOUSE_CHANNELS.items():
        frame = load_house(cleaned_dir, house, channel)
        minute = resample_house(frame, channel)
        minute["house"] = house
        featured = add_features(minute)
        featured["house"] = house

        if house in TRAIN_HOUSES:
            train_frames.append(featured)
        elif house in VALIDATION_HOUSES:
            validation_frames.append(featured)
        elif house in TEST_HOUSES:
            test_frames.append(featured)

    train = pd.concat(train_frames)
    validation = pd.concat(validation_frames)
    test = pd.concat(test_frames)
    return train, validation, test


def fit_hour_profile(
    train: pd.DataFrame,
) -> pd.Series:
    return train.groupby("hour")["target"].mean()


def predict_hour_profile(
    frame: pd.DataFrame,
    profile: pd.Series,
) -> np.ndarray:
    return frame["hour"].map(profile).fillna(profile.mean()).to_numpy()


def metrics(
    actual: np.ndarray,
    predicted: np.ndarray,
) -> dict:
    actual = np.asarray(actual)
    predicted = np.asarray(predicted)
    active_actual = actual >= WASHING_ACTIVE_THRESHOLD_W
    active_predicted = predicted >= WASHING_ACTIVE_THRESHOLD_W

    rmse = float(np.sqrt(mean_squared_error(actual, predicted)))
    return {
        "mae_w": round(float(mean_absolute_error(actual, predicted)), 3),
        "rmse_w": round(rmse, 3),
        "actual_energy_kwh": round(float(actual.sum() / 60 / 1000), 4),
        "predicted_energy_kwh": round(float(predicted.sum() / 60 / 1000), 4),
        "energy_error_kwh": round(
            float((predicted.sum() - actual.sum()) / 60 / 1000), 4
        ),
        "active_precision": round(
            float(precision_score(active_actual, active_predicted, zero_division=0)), 4
        ),
        "active_recall": round(
            float(recall_score(active_actual, active_predicted, zero_division=0)), 4
        ),
        "active_f1": round(
            float(f1_score(active_actual, active_predicted, zero_division=0)), 4
        ),
    }


def evaluate_split(
    train: pd.DataFrame,
    validation: pd.DataFrame,
    test: pd.DataFrame,
) -> tuple[HistGradientBoostingRegressor, dict, dict, dict]:
    columns = feature_columns()

    profile = fit_hour_profile(train)
    validation_profile = predict_hour_profile(validation, profile)
    test_profile = predict_hour_profile(test, profile)

    always_off_validation = np.zeros(len(validation))
    always_off_test = np.zeros(len(test))

    model = HistGradientBoostingRegressor(
        max_iter=MODEL_MAX_ITERATIONS,
        learning_rate=MODEL_LEARNING_RATE,
        max_leaf_nodes=MODEL_MAX_LEAF_NODES,
        l2_regularization=MODEL_L2_REGULARIZATION,
        random_state=RANDOM_SEED,
    )
    model.fit(train[columns], train["target"])

    validation_model = model.predict(validation[columns])
    test_model = model.predict(test[columns])

    validation_metrics = {
        "always_off": metrics(validation["target"].to_numpy(), always_off_validation),
        "hour_profile": metrics(
            validation["target"].to_numpy(), validation_profile
        ),
        "hist_gradient_boosting": metrics(
            validation["target"].to_numpy(), validation_model
        ),
    }
    test_metrics = {
        "always_off": metrics(test["target"].to_numpy(), always_off_test),
        "hour_profile": metrics(test["target"].to_numpy(), test_profile),
        "hist_gradient_boosting": metrics(test["target"].to_numpy(), test_model),
    }

    predictions = {
        "validation_actual": validation["target"].to_numpy(),
        "validation_predicted": validation_model,
        "test_actual": test["target"].to_numpy(),
        "test_predicted": test_model,
        "test_index": test.index,
        "test_aggregate": test["aggregate"].to_numpy(),
    }
    return model, validation_metrics, test_metrics, predictions


def select_cycle_day(
    test_index: pd.DatetimeIndex,
    actual: np.ndarray,
) -> pd.Timestamp:
    actual_series = pd.Series(np.asarray(actual, dtype=float), index=test_index)
    full_index = pd.date_range(
        test_index.min().normalize(),
        test_index.max().normalize() + pd.Timedelta(days=1) - pd.Timedelta(minutes=1),
        freq="1min",
    )
    cycles = find_cycles(
        actual_series.reindex(full_index),
        threshold_w=WASHING_ACTIVE_THRESHOLD_W,
        minimum_minutes=WASHING_MINIMUM_CYCLE_MINUTES,
        pause_minutes=WASHING_MAXIMUM_PAUSE_MINUTES,
    )
    if not cycles:
        raise ValueError("Held-out evaluation data contain no complete washing cycle.")

    longest_cycle = max(cycles, key=lambda cycle: cycle["duration_minutes"])
    return longest_cycle["start"].normalize()


def worst_error_summary(predictions: dict) -> dict:
    actual = np.asarray(predictions["test_actual"])
    predicted = np.asarray(predictions["test_predicted"])
    error_position = int(np.argmax(np.abs(actual - predicted)))
    timestamp = pd.Timestamp(predictions["test_index"][error_position])

    return {
        "timestamp": timestamp.isoformat(),
        "actual_w": round(float(actual[error_position]), 3),
        "predicted_w": round(float(predicted[error_position]), 3),
        "absolute_error_w": round(
            float(abs(actual[error_position] - predicted[error_position])), 3
        ),
        "aggregate_w": round(
            float(predictions["test_aggregate"][error_position]), 3
        ),
        "actual_active": bool(actual[error_position] >= WASHING_ACTIVE_THRESHOLD_W),
        "predicted_active": bool(
            predicted[error_position] >= WASHING_ACTIVE_THRESHOLD_W
        ),
    }


def save_actual_vs_predicted(
    predictions: dict,
    output_dir: Path,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    actual = predictions["test_actual"]
    predicted = predictions["test_predicted"]
    test_index = pd.DatetimeIndex(predictions["test_index"])

    cycle_day_start = select_cycle_day(test_index, actual)
    cycle_day_end = cycle_day_start + pd.Timedelta(days=1)
    day_positions = np.flatnonzero(
        (test_index >= cycle_day_start) & (test_index < cycle_day_end)
    )
    day_start = int(day_positions[0])
    day_end = int(day_positions[-1]) + 1

    fig, ax = plt.subplots(figsize=(13, 5))
    ax.plot(
        test_index[day_start:day_end],
        actual[day_start:day_end],
        label="Actual",
        linewidth=0.8,
    )
    ax.plot(
        test_index[day_start:day_end],
        predicted[day_start:day_end],
        label="Predicted",
        linewidth=0.8,
    )
    ax.axhline(
        WASHING_ACTIVE_THRESHOLD_W,
        color="grey",
        linestyle="--",
        linewidth=0.8,
        label=f"{WASHING_ACTIVE_THRESHOLD_W} W active threshold",
    )
    ax.set_title(
        f"House 17: held-out day containing a detected wash cycle "
        f"({cycle_day_start:%Y-%m-%d})"
    )
    ax.set_xlabel("Time")
    ax.set_ylabel("Washing-machine power (W)")
    ax.legend()
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output_dir / "model_actual_vs_predicted_24h.png", dpi=150)
    plt.close(fig)

    worst = int(np.argmax(np.abs(actual - predicted)))
    start_time = test_index[worst] - pd.Timedelta(minutes=60)
    end_time = test_index[worst] + pd.Timedelta(minutes=60)
    region = (test_index >= start_time) & (test_index <= end_time)

    fig, ax = plt.subplots(figsize=(13, 5))
    ax.plot(test_index[region], actual[region], label="Actual", linewidth=0.8)
    ax.plot(test_index[region], predicted[region], label="Predicted", linewidth=0.8)
    ax.set_title("House 17: 2-hour region around the largest absolute error")
    ax.set_xlabel("Time")
    ax.set_ylabel("Washing-machine power (W)")
    ax.legend()
    ax.grid(alpha=0.2)
    fig.tight_layout()
    fig.savefig(output_dir / "model_failure_region.png", dpi=150)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser(description="Train and evaluate washing-machine NILM.")
    parser.add_argument("--cleaned-dir", type=Path, default=CLEANED_DATA_DIR)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()

    train, validation, test = prepare_split(args.cleaned_dir)
    model, validation_metrics, test_metrics, predictions = evaluate_split(
        train, validation, test
    )
    prediction_plot_day = select_cycle_day(
        pd.DatetimeIndex(predictions["test_index"]),
        predictions["test_actual"],
    )

    results = {
        "train_houses": list(TRAIN_HOUSES),
        "validation_houses": list(VALIDATION_HOUSES),
        "test_houses": list(TEST_HOUSES),
        "train_rows": len(train),
        "validation_rows": len(validation),
        "test_rows": len(test),
        "validation_metrics": validation_metrics,
        "test_metrics": test_metrics,
        "prediction_plot_day": prediction_plot_day.date().isoformat(),
        "worst_test_error": worst_error_summary(predictions),
    }

    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "model_results.json").write_text(
        json.dumps(results, indent=2) + "\n"
    )

    metric_rows = []
    for split, split_metrics in (
        ("validation", validation_metrics),
        ("test", test_metrics),
    ):
        for model_name, model_metric in split_metrics.items():
            row = {"split": split, "model": model_name}
            row.update(model_metric)
            metric_rows.append(row)

    pd.DataFrame(metric_rows).to_csv(
        args.output_dir / "model_metrics.csv", index=False
    )
    joblib.dump(model, args.output_dir / "washing_disaggregation_model.joblib")
    save_actual_vs_predicted(predictions, args.output_dir / "figures")

    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
