from pathlib import Path

import pandas as pd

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


def match_directory_records(
    match_directory: Path,
    top_speeds: dict[int, float],
    settings: RecoverySettings,
) -> pd.DataFrame:
    match = load_match_tracking(match_directory)
    events = read_dynamic_events(match_directory)
    losses = find_possession_losses(events)
    signs = attack_signs(events)
    return match_recovery_records(match, losses, signs, top_speeds, settings)


def data_directory_records(data_directory: Path, settings: RecoverySettings) -> pd.DataFrame:
    top_speeds = read_top_speeds(data_directory / "aggregates")
    match_directories = discover_match_directories(data_directory)
    match_tables = [
        match_directory_records(match_directory, top_speeds, settings)
        for match_directory in match_directories
    ]
    return pd.concat(match_tables, ignore_index=True)
