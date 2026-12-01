import numpy as np
import pandas as pd

from recovery_clock.team_clock import goal_side_counts


def seen_at_both(records: pd.DataFrame) -> pd.Series:
    return records["seen_at_loss"].astype(bool) & records["seen_at_end"].astype(bool)


def recovery_debt(records: pd.DataFrame) -> pd.Series:
    actual_or_window_end = records["actual_time"].fillna(records["window_seconds"])
    return actual_or_window_end - records["envelope_time"]


def could_be_back_by(records: pd.DataFrame, seconds: float) -> pd.Series:
    return records["envelope_time"] <= seconds


def was_back_by(records: pd.DataFrame, seconds: float) -> pd.Series:
    return records["actual_time"] <= seconds


def could_be_back_count(records: pd.DataFrame, seconds: float) -> int:
    could_be_back = could_be_back_by(records, seconds)
    return int(could_be_back.sum())


def was_back_count(records: pd.DataFrame, seconds: float) -> int:
    was_back = was_back_by(records, seconds)
    return int(was_back.sum())


def could_be_back_counts(records: pd.DataFrame, elapsed_seconds: np.ndarray) -> np.ndarray:
    possible_times = records["envelope_time"].to_numpy()
    return goal_side_counts(possible_times, elapsed_seconds)


def was_back_counts(records: pd.DataFrame, elapsed_seconds: np.ndarray) -> np.ndarray:
    actual_times = records["actual_time"].to_numpy()
    return goal_side_counts(actual_times, elapsed_seconds)
