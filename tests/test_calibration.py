import pandas as pd
import pytest

from recovery_clock.calibration_cli import (
    ACCELERATION_GRID,
    REACTION_TIME_GRID,
    RIVAL_SPEED_GRID,
    NoValidParameterError,
    grid_settings,
    tightest_valid_parameter,
)
from recovery_clock.match_model import RecoverySettings


def test_every_acceleration_is_tried_with_the_default_rival_speed():
    acceleration_settings = grid_settings()["max_acceleration"]
    accelerations = [settings.max_acceleration for settings in acceleration_settings]
    rival_speeds = {settings.rival_constant_speed for settings in acceleration_settings}
    assert accelerations == list(ACCELERATION_GRID)
    assert rival_speeds == {RecoverySettings().rival_constant_speed}


def test_every_rival_speed_is_tried_with_the_default_acceleration():
    rival_settings = grid_settings()["rival_constant_speed"]
    rival_speeds = [settings.rival_constant_speed for settings in rival_settings]
    accelerations = {settings.max_acceleration for settings in rival_settings}
    assert rival_speeds == list(RIVAL_SPEED_GRID)
    assert accelerations == {RecoverySettings().max_acceleration}


def test_the_tightest_value_within_the_violation_target_is_picked():
    table = pd.DataFrame(
        {
            "parameter": [3.0, 3.5, 4.0, 4.5],
            "violation_rate": [0.05, 0.01, 0.0, 0.0],
            "mean_slack": [0.2, 0.4, 0.6, 0.8],
        }
    )
    assert tightest_valid_parameter(table, "max_acceleration") == 3.5


def test_a_grid_with_no_valid_value_stops_with_a_clear_message():
    table = pd.DataFrame({"parameter": [4.0, 4.5], "violation_rate": [0.2, 0.1], "mean_slack": [0.3, 0.5]})
    with pytest.raises(NoValidParameterError, match="rival_constant_speed"):
        tightest_valid_parameter(table, "rival_constant_speed")


def test_every_reaction_time_is_tried_with_the_other_defaults():
    reaction_time_settings = grid_settings()["rival_reaction_time"]
    reaction_times = [settings.rival_reaction_time for settings in reaction_time_settings]
    accelerations = {settings.max_acceleration for settings in reaction_time_settings}
    assert reaction_times == list(REACTION_TIME_GRID)
    assert accelerations == {RecoverySettings().max_acceleration}
