from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class MatchTracking:
    match_id: str
    frame_numbers: np.ndarray
    frame_rate: float
    periods: np.ndarray
    ball_x: np.ndarray
    ball_y: np.ndarray
    player_ids: np.ndarray
    player_x: np.ndarray
    player_y: np.ndarray
    player_detected: np.ndarray
    player_team_ids: np.ndarray
    goalkeeper_mask: np.ndarray


@dataclass(frozen=True)
class PossessionLoss:
    frame_number: int
    period: int
    losing_team_id: int
    window_end_frame: int | None


@dataclass(frozen=True)
class RecoverySettings:
    max_acceleration: float = 5.0
    max_speed: float = 7.9
    rival_constant_speed: float = 5.5
    rival_reaction_time: float = 0.0
    goal_side_margin: float = 1.0
    horizon_seconds: float = 8.0
    minimum_window_seconds: float = 2.0
    minimum_required_distance: float = 0.5
    smoothing_seconds: float = 0.5
    velocity_lag_seconds: float = 0.2


@dataclass(frozen=True)
class TransitionWindow:
    elapsed_seconds: np.ndarray
    ball_goalward: np.ndarray
    defender_ids: np.ndarray
    defender_goalward: np.ndarray
    defender_initial_goalward_speed: np.ndarray
    defender_seen: np.ndarray


def blank_tracking_arrays(first_frame: int, frame_count: int, player_count: int) -> dict[str, np.ndarray]:
    return {
        "frame_numbers": np.arange(first_frame, first_frame + frame_count),
        "periods": np.zeros(frame_count, dtype=np.int8),
        "ball_x": np.full(frame_count, np.nan, dtype=np.float32),
        "ball_y": np.full(frame_count, np.nan, dtype=np.float32),
        "player_x": np.full((frame_count, player_count), np.nan, dtype=np.float32),
        "player_y": np.full((frame_count, player_count), np.nan, dtype=np.float32),
        "player_detected": np.zeros((frame_count, player_count), dtype=bool),
    }
