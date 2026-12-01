from pathlib import Path

import pandas as pd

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


def match_directory_records(
    match_directory: Path,
    settings: RecoverySettings,
) -> pd.DataFrame:
    match = load_match_tracking(match_directory)
    events = read_dynamic_events(match_directory)
    timeline = possession_timeline(events)
    losses = find_possession_losses(timeline)
    signs = attack_signs(timeline)
    return match_recovery_records(match, losses, signs, settings)


def data_directory_records(data_directory: Path, settings: RecoverySettings) -> pd.DataFrame:
    match_directories = discover_match_directories(data_directory)
    match_tables = [
        match_directory_records(match_directory, settings) for match_directory in match_directories
    ]
    return pd.concat(match_tables, ignore_index=True)
