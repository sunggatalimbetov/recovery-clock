import json

import pandas as pd
import pytest

from recovery_clock.match_model import PossessionLoss
from recovery_clock.skillcorner_adapter import (
    UnexpectedEventValueError,
    attack_signs,
    danger_followed,
    discover_match_directories,
    find_possession_losses,
    first_danger_frame,
    load_match_tracking,
    possession_shares,
    role_group,
)


def player_entry(player_id: int, team_id: int, acronym: str) -> dict:
    return {
        "id": player_id,
        "team_id": team_id,
        "short_name": f"P{player_id}",
        "player_role": {"acronym": acronym},
    }


def metadata() -> dict:
    return {
        "players": [player_entry(1, 100, "CB"), player_entry(2, 200, "CF"), player_entry(3, 100, "GK")],
        "match_periods": [
            {"start_frame": 10, "end_frame": 14, "duration_frames": 5, "duration_minutes": 0.5 / 60}
        ],
        "pitch_length": 105,
        "pitch_width": 68,
    }


def tracking_line(frame_number: int) -> str:
    players = [{"player_id": 1, "x": 1.0 * frame_number, "y": 0.0, "is_detected": True}]
    frame = {
        "frame": frame_number,
        "period": 1 if frame_number >= 10 else None,
        "ball_data": {"x": 0.5, "y": None},
        "player_data": players,
    }
    return json.dumps(frame)


def possession_rows() -> pd.DataFrame:
    rows = [
        (10, 100, "pass_reception", True, "left_to_right"),
        (12, 200, "recovery", True, "right_to_left"),
        (14, 100, "pass_interception", True, "left_to_right"),
    ]
    columns = [
        "frame_start",
        "team_id",
        "start_type",
        "first_player_possession_in_team_possession",
        "attacking_side",
    ]
    table = pd.DataFrame(rows, columns=columns)
    table["event_type"] = "player_possession"
    table["period"] = 1
    return table


def write_match(directory) -> None:
    match_directory = directory / "matches" / "77"
    match_directory.mkdir(parents=True)
    (match_directory / "77_match.json").write_text(json.dumps(metadata()))
    lines = [tracking_line(frame_number) for frame_number in range(8, 15)]
    (match_directory / "77_tracking_extrapolated.jsonl").write_text("\n".join(lines) + "\n")
    possession_rows().to_csv(match_directory / "77_dynamic_events.csv", index=False)


def test_tracking_is_loaded_on_a_contiguous_frame_grid(tmp_path):
    write_match(tmp_path)
    match = load_match_tracking(discover_match_directories(tmp_path)[0])
    assert match.frame_numbers.tolist() == [10, 11, 12, 13, 14]
    assert match.player_x[:, 0].tolist() == [10.0, 11.0, 12.0, 13.0, 14.0]
    assert match.goalkeeper_mask.tolist() == [False, False, True]
    assert match.frame_rate == 10.0


def test_losses_are_found_where_the_other_team_regains(tmp_path):
    write_match(tmp_path)
    events = pd.read_csv(tmp_path / "matches" / "77" / "77_dynamic_events.csv")
    losses = find_possession_losses(events)
    assert [(loss.frame_number, loss.losing_team_id) for loss in losses] == [(12, 100), (14, 200)]
    assert losses[0].window_end_frame == 13


def test_the_attack_sign_of_a_team_follows_its_attacking_side_in_the_events(tmp_path):
    write_match(tmp_path)
    events = pd.read_csv(tmp_path / "matches" / "77" / "77_dynamic_events.csv")
    assert attack_signs(events)[(1, 200)] == -1.0


def events_with_blank(tmp_path, column: str) -> pd.DataFrame:
    table = possession_rows()
    table[column] = table[column].astype(object)
    table.loc[1, column] = None
    events_path = tmp_path / "events.csv"
    table.to_csv(events_path, index=False)
    return pd.read_csv(events_path)


def test_a_blank_attacking_side_stops_with_a_clear_message(tmp_path):
    events = events_with_blank(tmp_path, "attacking_side")
    with pytest.raises(UnexpectedEventValueError, match="attacking_side"):
        attack_signs(events)


def test_a_blank_first_possession_flag_stops_with_a_clear_message(tmp_path):
    events = events_with_blank(tmp_path, "first_player_possession_in_team_possession")
    with pytest.raises(UnexpectedEventValueError, match="first_player_possession_in_team_possession"):
        find_possession_losses(events)


def test_a_regain_across_half_time_is_not_a_loss():
    events = possession_rows()
    events.loc[1, "period"] = 2
    events.loc[2, "period"] = 2
    losses = find_possession_losses(events)
    assert [(loss.frame_number, loss.period) for loss in losses] == [(14, 2)]


def test_role_acronyms_map_to_the_registered_groups():
    assert role_group("LCB") == "centre back"
    assert role_group("RWB") == "full back"
    assert role_group("LM") == "winger"
    assert role_group("SUB") is None
    assert role_group("GK") is None


def danger_events(shot_frame: int, losing_team_regain_frame: int) -> pd.DataFrame:
    rows = [
        (100, 200, "pass", False, "right_to_left"),
        (losing_team_regain_frame, 100, "pass", False, "left_to_right"),
        (shot_frame, 200, "shot", False, "right_to_left"),
    ]
    columns = ["frame_start", "team_id", "end_type", "penalty_area_end", "attacking_side"]
    table = pd.DataFrame(rows, columns=columns)
    table["event_type"] = "player_possession"
    table["period"] = 1
    table["first_player_possession_in_team_possession"] = True
    table["frame_end"] = table["frame_start"] + 5
    return table


def test_danger_counts_a_shot_before_the_losing_team_wins_the_ball_back():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=10**9)
    events = danger_events(shot_frame=180, losing_team_regain_frame=240)
    assert danger_followed(events, loss, frame_rate=10.0)


def test_danger_ignores_a_shot_after_the_losing_team_wins_the_ball_back():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=10**9)
    events = danger_events(shot_frame=180, losing_team_regain_frame=150)
    assert not danger_followed(events, loss, frame_rate=10.0)


def test_danger_ignores_a_shot_after_fifteen_seconds():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=10**9)
    events = danger_events(shot_frame=251, losing_team_regain_frame=400)
    assert not danger_followed(events, loss, frame_rate=10.0)


def test_possession_share_is_the_count_of_player_possessions():
    events = danger_events(shot_frame=180, losing_team_regain_frame=240)
    assert possession_shares(events) == {100: 1 / 3, 200: 2 / 3}


def test_first_danger_frame_is_the_end_of_the_first_dangerous_possession():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=10**9)
    events = danger_events(shot_frame=180, losing_team_regain_frame=240)
    assert first_danger_frame(events, loss, frame_rate=10.0) == 185


def test_there_is_no_danger_frame_after_the_losing_team_wins_the_ball_back():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=10**9)
    events = danger_events(shot_frame=180, losing_team_regain_frame=150)
    assert first_danger_frame(events, loss, frame_rate=10.0) is None
