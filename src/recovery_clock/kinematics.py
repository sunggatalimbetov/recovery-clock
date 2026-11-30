import numpy as np
import pandas as pd


def seconds_to_frames(seconds: float, frame_rate: float) -> int:
    frame_count = round(seconds * frame_rate)
    return max(frame_count, 1)


def smooth_positions(positions: np.ndarray, frame_rate: float, smoothing_seconds: float) -> np.ndarray:
    window_frames = seconds_to_frames(smoothing_seconds, frame_rate)
    minimum_frames = max(window_frames // 2 + 1, 1)
    position_table = pd.DataFrame(positions)
    rolling_window = position_table.rolling(window_frames, center=True, min_periods=minimum_frames)
    smoothed_table = rolling_window.mean()
    return smoothed_table.to_numpy()


def trailing_smooth_positions(
    positions: np.ndarray, frame_rate: float, smoothing_seconds: float
) -> np.ndarray:
    window_frames = seconds_to_frames(smoothing_seconds, frame_rate)
    minimum_frames = window_frames // 2 + 1
    position_table = pd.DataFrame(positions)
    rolling_window = position_table.rolling(window_frames, min_periods=minimum_frames)
    smoothed_table = rolling_window.mean()
    return smoothed_table.to_numpy()


def backward_velocity(positions: np.ndarray, frame_rate: float, lag_seconds: float) -> np.ndarray:
    lag_frames = seconds_to_frames(lag_seconds, frame_rate)
    lag_duration = lag_frames / frame_rate
    velocities = np.full(positions.shape, np.nan)
    displacement = positions[lag_frames:] - positions[:-lag_frames]
    velocities[lag_frames:] = displacement / lag_duration
    return velocities


def interpolate_gaps(values: np.ndarray) -> np.ndarray:
    value_series = pd.Series(values)
    filled_series = value_series.interpolate(limit_direction="both")
    return filled_series.to_numpy()
