import numpy as np


def reachable_goalward_distance(
    elapsed_seconds: np.ndarray,
    initial_goalward_speed: float,
    max_acceleration: float,
    max_speed: float,
) -> np.ndarray:
    speed_cap = max(max_speed, initial_goalward_speed)
    time_to_reach_cap = (speed_cap - initial_goalward_speed) / max_acceleration
    accelerating_distance = (
        initial_goalward_speed * elapsed_seconds + 0.5 * max_acceleration * elapsed_seconds**2
    )
    distance_when_capped = (
        initial_goalward_speed * time_to_reach_cap + 0.5 * max_acceleration * time_to_reach_cap**2
    )
    cruising_distance = distance_when_capped + speed_cap * (elapsed_seconds - time_to_reach_cap)
    still_accelerating = elapsed_seconds <= time_to_reach_cap
    return np.where(still_accelerating, accelerating_distance, cruising_distance)


def constant_speed_distance(elapsed_seconds: np.ndarray, speed: float) -> np.ndarray:
    return speed * elapsed_seconds


def time_to_intercept_distance(
    elapsed_seconds: np.ndarray,
    initial_goalward_speed: float,
    reaction_time: float,
    max_speed: float,
) -> np.ndarray:
    turning_seconds = max(-initial_goalward_speed, 0.0)
    running_start = turning_seconds + reaction_time
    reaction_distance = initial_goalward_speed * reaction_time
    running_distance = reaction_distance + max_speed * (elapsed_seconds - running_start)
    return np.where(elapsed_seconds >= running_start, running_distance, -np.inf)


def first_time_reaching(
    elapsed_seconds: np.ndarray,
    reachable_distance: np.ndarray,
    required_distance: np.ndarray,
) -> float:
    reached = reachable_distance >= required_distance
    if not reached.any():
        return float("nan")
    first_index = int(np.argmax(reached))
    return float(elapsed_seconds[first_index])


def first_goal_side_time(
    elapsed_seconds: np.ndarray,
    player_goalward: np.ndarray,
    ball_goalward: np.ndarray,
    goal_side_margin: float,
) -> float:
    goal_side_line = ball_goalward + goal_side_margin
    is_goal_side = player_goalward >= goal_side_line
    if not is_goal_side.any():
        return float("nan")
    first_index = int(np.argmax(is_goal_side))
    return float(elapsed_seconds[first_index])


def required_goalward_distance(
    player_start_goalward: float,
    ball_goalward: np.ndarray,
    goal_side_margin: float,
) -> np.ndarray:
    goal_side_line = ball_goalward + goal_side_margin
    return goal_side_line - player_start_goalward
