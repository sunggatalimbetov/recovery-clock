from pathlib import Path

import pandas as pd

from recovery_clock.match_model import RecoverySettings
from recovery_clock.recovery import match_recovery_records
from recovery_clock.skillcorner_adapter import discover_match_directories, open_match_session


def match_directory_records(
    match_directory: Path,
    settings: RecoverySettings,
) -> pd.DataFrame:
    session = open_match_session(match_directory)
    return match_recovery_records(session.tracking, session.losses, session.attack_signs, settings)


def data_directory_records(data_directory: Path, settings: RecoverySettings) -> pd.DataFrame:
    match_directories = discover_match_directories(data_directory)
    match_tables = [
        match_directory_records(match_directory, settings) for match_directory in match_directories
    ]
    return pd.concat(match_tables, ignore_index=True)
