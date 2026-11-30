import argparse
import json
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
    read_dynamic_events,
    read_top_speeds,
)

ACCELERATION_GRID = np.arange(3.0, 7.01, 0.5)
RIVAL_SPEED_GRID = np.arange(4.0, 9.01, 0.5)
TARGET_VIOLATION_RATE = 0.01


def grid_settings() -> list[RecoverySettings]:
    base_settings = RecoverySettings()
    paired_values = zip(ACCELERATION_GRID, RIVAL_SPEED_GRID, strict=False)
    return [
        replace(base_settings, max_acceleration=float(acceleration), rival_constant_speed=float(speed))
        for acceleration, speed in paired_values
    ]


def grid_records(data_directory: Path) -> pd.DataFrame:
    top_speeds = read_top_speeds(data_directory / "aggregates")
    tables = []
    for match_directory in discover_match_directories(data_directory):
        match = load_match_tracking(match_directory)
        events = read_dynamic_events(match_directory)
        losses = find_possession_losses(events)
        signs = attack_signs(events)
        for settings in grid_settings():
            records = match_recovery_records(match, losses, signs, top_speeds, settings)
            records["max_acceleration"] = settings.max_acceleration
            records["rival_constant_speed"] = settings.rival_constant_speed
            tables.append(records)
    return pd.concat(tables, ignore_index=True)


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


def tightest_valid_parameter(table: pd.DataFrame) -> float:
    valid_rows = table.loc[table["violation_rate"] <= TARGET_VIOLATION_RATE]
    tightest_row = valid_rows.loc[valid_rows["mean_slack"].idxmin()]
    return float(tightest_row["parameter"])


def main() -> None:
    parser = argparse.ArgumentParser(prog="recovery-clock-calibrate")
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    records = grid_records(arguments.data_dir)
    envelope_table = grid_table(records, "envelope", "max_acceleration")
    rival_table = grid_table(records, "constant_speed", "rival_constant_speed")
    calibration = {
        "target_violation_rate": TARGET_VIOLATION_RATE,
        "max_acceleration": tightest_valid_parameter(envelope_table),
        "rival_constant_speed": tightest_valid_parameter(rival_table),
        "envelope_grid": envelope_table.to_dict(orient="records"),
        "rival_grid": rival_table.to_dict(orient="records"),
    }
    arguments.out.mkdir(parents=True, exist_ok=True)
    calibration_path = arguments.out / "calibration.json"
    calibration_path.write_text(json.dumps(calibration, indent=2))
    print(json.dumps(calibration, indent=2))
