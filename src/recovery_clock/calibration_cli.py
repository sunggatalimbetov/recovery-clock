import argparse
import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

from recovery_clock.evaluation import achieved_recoveries, add_slack_columns
from recovery_clock.match_model import RecoverySettings
from recovery_clock.recovery import match_recovery_records
from recovery_clock.skillcorner_adapter import (
    attack_signs,
    discover_match_directories,
    find_possession_losses,
    load_match_tracking,
    possession_timeline,
    read_dynamic_events,
)

ACCELERATION_GRID = np.arange(3.0, 7.01, 0.5)
RIVAL_SPEED_GRID = np.arange(4.0, 9.01, 0.5)
REACTION_TIME_GRID = np.round(np.arange(0.0, 2.01, 0.05), 2)
TARGET_VIOLATION_RATE = 0.01


class NoValidParameterError(ValueError):
    pass


def grid_settings() -> dict[str, list[RecoverySettings]]:
    base_settings = RecoverySettings()
    return {
        "max_acceleration": [
            replace(base_settings, max_acceleration=float(acceleration)) for acceleration in ACCELERATION_GRID
        ],
        "rival_constant_speed": [
            replace(base_settings, rival_constant_speed=float(speed)) for speed in RIVAL_SPEED_GRID
        ],
        "rival_reaction_time": [
            replace(base_settings, rival_reaction_time=float(reaction_time))
            for reaction_time in REACTION_TIME_GRID
        ],
    }


def grid_records(data_directory: Path) -> dict[str, pd.DataFrame]:
    settings_by_parameter = grid_settings()
    tables = {parameter_column: [] for parameter_column in settings_by_parameter}
    for match_directory in discover_match_directories(data_directory):
        match = load_match_tracking(match_directory)
        events = read_dynamic_events(match_directory)
        timeline = possession_timeline(events)
        losses = find_possession_losses(timeline)
        signs = attack_signs(timeline)
        for parameter_column, settings_list in settings_by_parameter.items():
            for settings in settings_list:
                records = match_recovery_records(match, losses, signs, settings)
                records[parameter_column] = getattr(settings, parameter_column)
                tables[parameter_column].append(records)
    return {
        parameter_column: pd.concat(table_list, ignore_index=True)
        for parameter_column, table_list in tables.items()
    }


def grid_table(records: pd.DataFrame, method_name: str, parameter_column: str) -> pd.DataFrame:
    rows = []
    for parameter_value, group in records.groupby(parameter_column):
        achieved = add_slack_columns(achieved_recoveries(group))
        violation_rate = achieved[f"{method_name}_violation"].mean()
        mean_slack = achieved[f"{method_name}_slack"].mean()
        rows.append(
            {"parameter": parameter_value, "violation_rate": violation_rate, "mean_slack": mean_slack}
        )
    return pd.DataFrame(rows)


def tightest_valid_parameter(table: pd.DataFrame, parameter_column: str) -> float:
    valid_rows = table.loc[table["violation_rate"] <= TARGET_VIOLATION_RATE]
    if valid_rows.empty:
        target = f"{TARGET_VIOLATION_RATE:.0%}"
        message = f"No {parameter_column} grid value keeps the violation rate at or under {target}."
        raise NoValidParameterError(message)
    tightest_row = valid_rows.loc[valid_rows["mean_slack"].idxmin()]
    return float(tightest_row["parameter"])


def least_violated_parameter(table: pd.DataFrame) -> float:
    ordered_rows = table.sort_values(["violation_rate", "mean_slack"])
    return float(ordered_rows.iloc[0]["parameter"])


def reaction_time_choice(table: pd.DataFrame) -> tuple[float, bool]:
    try:
        return tightest_valid_parameter(table, "rival_reaction_time"), True
    except NoValidParameterError:
        return least_violated_parameter(table), False


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="recovery-clock-calibrate")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    return parser.parse_args()


def calibration_summary(records: dict[str, pd.DataFrame]) -> dict:
    envelope_table = grid_table(records["max_acceleration"], "envelope", "max_acceleration")
    rival_table = grid_table(records["rival_constant_speed"], "constant_speed", "rival_constant_speed")
    reaction_table = grid_table(records["rival_reaction_time"], "time_to_intercept", "rival_reaction_time")
    try:
        max_acceleration = tightest_valid_parameter(envelope_table, "max_acceleration")
        rival_constant_speed = tightest_valid_parameter(rival_table, "rival_constant_speed")
    except NoValidParameterError as error:
        sys.exit(str(error))
    rival_reaction_time, reaction_time_meets_target = reaction_time_choice(reaction_table)
    return {
        "target_violation_rate": TARGET_VIOLATION_RATE,
        "max_acceleration": max_acceleration,
        "rival_constant_speed": rival_constant_speed,
        "rival_reaction_time": rival_reaction_time,
        "rival_reaction_time_meets_target": reaction_time_meets_target,
        "envelope_grid": envelope_table.to_dict(orient="records"),
        "rival_grid": rival_table.to_dict(orient="records"),
        "reaction_time_grid": reaction_table.to_dict(orient="records"),
    }


def write_calibration(calibration: dict, output_directory: Path) -> None:
    output_directory.mkdir(parents=True, exist_ok=True)
    calibration_path = output_directory / "calibration.json"
    calibration_path.write_text(json.dumps(calibration, indent=2))
    print(json.dumps(calibration, indent=2))


def main() -> None:
    arguments = parse_arguments()
    records = grid_records(arguments.data_dir)
    calibration = calibration_summary(records)
    write_calibration(calibration, arguments.out)
