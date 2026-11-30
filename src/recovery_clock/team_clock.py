import numpy as np


def goal_side_counts(reach_times: np.ndarray, elapsed_seconds: np.ndarray) -> np.ndarray:
    reached = reach_times[None, :] <= elapsed_seconds[:, None]
    return reached.sum(axis=1)


def kth_recovery_time(reach_times: np.ndarray, defender_count: int) -> float:
    finite_times = np.sort(reach_times[np.isfinite(reach_times)])
    if len(finite_times) < defender_count:
        return float("nan")
    return float(finite_times[defender_count - 1])
