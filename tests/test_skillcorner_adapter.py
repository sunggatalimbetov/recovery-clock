import json

import numpy as np
import pandas as pd
import pytest

from recovery_clock.match_model import PossessionLoss
from recovery_clock.runreach import OffBallRun, RunReachSettings, match_run_verdicts
from recovery_clock.skillcorner_adapter import (
    Danger,
    UnexpectedEventValueError,
    attack_signs,
    discover_match_directories,
    find_off_ball_runs,
    find_possession_losses,
    first_danger,
    load_match_off_ball_runs,
    open_match_session,
    pitch_half_dimensions,
    player_role_groups,
    player_short_names,
    possession_shares,
    possession_timeline,
    role_group,
    team_short_names,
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
        "home_team": {"id": 100, "short_name": "Home"},
        "away_team": {"id": 200, "short_name": "Away"},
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
    match_directory = discover_match_directories(tmp_path)[0]
    match = open_match_session(match_directory).tracking
    assert match.frame_numbers.tolist() == [10, 11, 12, 13, 14]
    assert match.player_x[:, 0].tolist() == [10.0, 11.0, 12.0, 13.0, 14.0]
    assert match.goalkeeper_mask.tolist() == [False, False, True]
    assert match.frame_rate == 10.0


def test_missing_tracking_values_stay_blank_and_unseen(tmp_path):
    write_match(tmp_path)
    match_directory = discover_match_directories(tmp_path)[0]
    match = open_match_session(match_directory).tracking
    assert match.periods.dtype == np.int8
    assert match.ball_y.dtype == np.float32
    assert match.player_x.dtype == np.float32
    assert np.isnan(match.ball_y).all()
    assert np.isnan(match.player_x[:, 1:]).all()
    assert match.player_detected[:, 0].all()
    assert not match.player_detected[:, 1:].any()


def test_a_match_session_answers_losses_sides_names_and_pitch_from_one_folder(tmp_path):
    write_match(tmp_path)
    match_directory = discover_match_directories(tmp_path)[0]
    session = open_match_session(match_directory)
    assert [loss.frame_number for loss in session.losses] == [12, 14]
    assert session.attack_signs[(1, 200)] == -1.0
    assert player_short_names(session) == {1: "P1", 2: "P2", 3: "P3"}
    assert team_short_names(session) == {100: "Home", 200: "Away"}
    assert pitch_half_dimensions(session) == (52.5, 34.0)
    assert player_role_groups(session) == {1: "centre back", 2: "forward", 3: None}


def test_losses_are_found_where_the_other_team_regains(tmp_path):
    write_match(tmp_path)
    events = pd.read_csv(tmp_path / "matches" / "77" / "77_dynamic_events.csv")
    timeline = possession_timeline(events)
    losses = find_possession_losses(timeline)
    assert [(loss.frame_number, loss.losing_team_id) for loss in losses] == [(12, 100), (14, 200)]
    assert losses[0].window_end_frame == 13


def test_a_loss_with_no_later_possession_has_no_window_end(tmp_path):
    write_match(tmp_path)
    events = pd.read_csv(tmp_path / "matches" / "77" / "77_dynamic_events.csv")
    timeline = possession_timeline(events)
    losses = find_possession_losses(timeline)
    assert losses[1].window_end_frame is None


def test_the_attack_sign_of_a_team_follows_its_attacking_side_in_the_events(tmp_path):
    write_match(tmp_path)
    events = pd.read_csv(tmp_path / "matches" / "77" / "77_dynamic_events.csv")
    timeline = possession_timeline(events)
    assert attack_signs(timeline)[(1, 200)] == -1.0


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
        possession_timeline(events)


def test_a_blank_first_possession_flag_stops_with_a_clear_message(tmp_path):
    events = events_with_blank(tmp_path, "first_player_possession_in_team_possession")
    with pytest.raises(UnexpectedEventValueError, match="first_player_possession_in_team_possession"):
        possession_timeline(events)


def test_a_regain_across_half_time_is_not_a_loss():
    events = possession_rows()
    events.loc[1, "period"] = 2
    events.loc[2, "period"] = 2
    timeline = possession_timeline(events)
    losses = find_possession_losses(timeline)
    assert [(loss.frame_number, loss.period) for loss in losses] == [(14, 2)]


def test_role_acronyms_map_to_the_registered_groups():
    assert role_group("LCB") == "centre back"
    assert role_group("RWB") == "full back"
    assert role_group("LM") == "winger"
    assert role_group("SUB") is None
    assert role_group("GK") is None


def danger_events(danger_frame: int, losing_team_regain_frame: int, end_type: str = "shot") -> pd.DataFrame:
    rows = [
        (100, 200, "pass", False, "right_to_left"),
        (losing_team_regain_frame, 100, "pass", False, "left_to_right"),
        (danger_frame, 200, end_type, end_type != "shot", "right_to_left"),
    ]
    columns = ["frame_start", "team_id", "end_type", "penalty_area_end", "attacking_side"]
    table = pd.DataFrame(rows, columns=columns)
    table["event_type"] = "player_possession"
    table["period"] = 1
    table["first_player_possession_in_team_possession"] = True
    table["frame_end"] = table["frame_start"] + 5
    return table


def test_danger_counts_a_shot_before_the_losing_team_wins_the_ball_back():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=None)
    events = danger_events(danger_frame=180, losing_team_regain_frame=240)
    timeline = possession_timeline(events)
    assert first_danger(timeline, loss, frame_rate=10.0) is not None


def test_danger_ignores_a_shot_after_the_losing_team_wins_the_ball_back():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=None)
    events = danger_events(danger_frame=180, losing_team_regain_frame=150)
    timeline = possession_timeline(events)
    assert first_danger(timeline, loss, frame_rate=10.0) is None


def test_danger_ignores_a_shot_after_fifteen_seconds():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=None)
    events = danger_events(danger_frame=251, losing_team_regain_frame=400)
    timeline = possession_timeline(events)
    assert first_danger(timeline, loss, frame_rate=10.0) is None


def test_possession_share_is_the_count_of_player_possessions():
    events = danger_events(danger_frame=180, losing_team_regain_frame=240)
    timeline = possession_timeline(events)
    assert possession_shares(timeline) == {100: 1 / 3, 200: 2 / 3}


def test_the_first_danger_is_the_end_frame_and_kind_of_the_first_dangerous_possession():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=None)
    events = danger_events(danger_frame=180, losing_team_regain_frame=240)
    timeline = possession_timeline(events)
    assert first_danger(timeline, loss, frame_rate=10.0) == Danger(frame=185, kind="shot")


def test_a_box_entry_is_a_danger_of_its_own_kind():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=None)
    events = danger_events(danger_frame=180, losing_team_regain_frame=240, end_type="pass")
    timeline = possession_timeline(events)
    assert first_danger(timeline, loss, frame_rate=10.0) == Danger(frame=185, kind="box entry")


def test_a_danger_with_no_later_regain_by_the_losing_team_still_counts():
    loss = PossessionLoss(frame_number=100, period=1, losing_team_id=100, window_end_frame=None)
    events = danger_events(danger_frame=180, losing_team_regain_frame=90)
    timeline = possession_timeline(events)
    assert first_danger(timeline, loss, frame_rate=10.0) == Danger(frame=185, kind="shot")


def off_ball_run_events() -> pd.DataFrame:
    rows = [
        ("r1", "off_ball_run", "behind", 1, 20, 45, 2, 200, True, True, None),
        ("p1", "passing_option", "pass", 1, 22, 35, 2, 200, True, True, "r1"),
        ("r2", "off_ball_run", "support", 1, 50, 70, 2, 200, False, False, None),
        ("r3", "off_ball_run", "behind", 1, 80, 95, 2, 200, True, False, None),
    ]
    columns = [
        "event_id",
        "event_type",
        "event_subtype",
        "period",
        "frame_start",
        "frame_end",
        "player_id",
        "team_id",
        "targeted",
        "received",
        "associated_off_ball_run_event_id",
    ]
    return pd.DataFrame(rows, columns=columns)


def test_off_ball_runs_use_targeted_pass_frame_when_linked_else_run_end():
    events = off_ball_run_events()
    runs = find_off_ball_runs(events)
    expected = [
        OffBallRun("r1", 1, 20, 35, 2, 200, "behind", True, True),
        OffBallRun("r2", 1, 50, 70, 2, 200, "support", False, False),
        OffBallRun("r3", 1, 80, 95, 2, 200, "behind", True, False),
    ]
    assert runs == expected


def run_match_tracking_line(frame_number: int) -> str:
    defender_seen = frame_number != 20
    players = [
        {"player_id": 1, "x": 0.0, "y": 0.0, "is_detected": defender_seen},
        {"player_id": 2, "x": 6.0, "y": 0.0, "is_detected": True},
        {"player_id": 3, "x": -40.0, "y": 0.0, "is_detected": True},
    ]
    frame = {
        "frame": frame_number,
        "period": 1,
        "ball_data": {"x": 0.0, "y": 0.0},
        "player_data": players,
    }
    return json.dumps(frame)


def run_match_events() -> pd.DataFrame:
    possessions = possession_rows()
    all_runs = off_ball_run_events()
    first_run_and_pass = all_runs.iloc[:2]
    return pd.concat([possessions, first_run_and_pass], ignore_index=True)


def write_run_match(directory):
    match_directory = directory / "matches" / "88"
    match_directory.mkdir(parents=True)
    match_metadata = {
        "players": [player_entry(1, 100, "CB"), player_entry(2, 200, "CF"), player_entry(3, 100, "GK")],
        "match_periods": [
            {"start_frame": 0, "end_frame": 59, "duration_frames": 60, "duration_minutes": 0.1}
        ],
        "pitch_length": 105,
        "pitch_width": 68,
        "home_team": {"id": 100, "short_name": "Home"},
        "away_team": {"id": 200, "short_name": "Away"},
    }
    metadata_text = json.dumps(match_metadata)
    metadata_path = match_directory / "88_match.json"
    metadata_path.write_text(metadata_text)
    lines = [run_match_tracking_line(frame_number) for frame_number in range(60)]
    tracking_text = "\n".join(lines) + "\n"
    tracking_path = match_directory / "88_tracking_extrapolated.jsonl"
    tracking_path.write_text(tracking_text)
    combined_events = run_match_events()
    events_path = match_directory / "88_dynamic_events.csv"
    combined_events.to_csv(events_path, index=False)
    return match_directory


def test_skillcorner_runs_preserve_seen_flags_into_run_verdicts(tmp_path):
    match_directory = write_run_match(tmp_path)
    session = open_match_session(match_directory)
    runs = load_match_off_ball_runs(match_directory)
    settings = RunReachSettings(smoothing_seconds=0.1)
    verdicts = match_run_verdicts(session.tracking, runs, settings)
    row = verdicts.iloc[0]
    assert row["run_id"] == "r1"
    assert row["critical_frame"] == 35
    assert not row["seen_at_start"]
    assert row["seen_at_end"]
    assert not row["all_defenders_seen_at_start"]
