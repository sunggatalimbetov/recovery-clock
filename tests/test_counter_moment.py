import json

import pandas as pd

from recovery_clock.counter_moment import MOMENT_PICKERS, best_counter
from recovery_clock.match_model import RecoverySettings

FRAME_COUNT = 200
HOME_LOSS_FRAME = 50
AWAY_LOSS_FRAME = 100


def lineup_entry(player_id: int, team_id: int, acronym: str) -> dict:
    return {
        "id": player_id,
        "team_id": team_id,
        "short_name": f"P{player_id}",
        "player_role": {"acronym": acronym},
    }


def fake_metadata() -> dict:
    lineup = [
        lineup_entry(1, 100, "CB"),
        lineup_entry(2, 100, "LB"),
        lineup_entry(5, 100, "RB"),
        lineup_entry(3, 100, "GK"),
        lineup_entry(4, 200, "CF"),
    ]
    return {
        "players": lineup,
        "match_periods": [
            {
                "start_frame": 0,
                "end_frame": FRAME_COUNT - 1,
                "duration_frames": FRAME_COUNT,
                "duration_minutes": FRAME_COUNT / 10 / 60,
            }
        ],
        "pitch_length": 105,
        "pitch_width": 68,
        "home_team": {"id": 100, "short_name": "Home"},
        "away_team": {"id": 200, "short_name": "Away"},
    }


def home_defender_x(frame_number: int, start_x: float) -> float:
    seconds_after_home_loss = max(frame_number - HOME_LOSS_FRAME, 0) / 10
    return start_x - seconds_after_home_loss


def fake_tracking_line(frame_number: int) -> str:
    players = [
        {"player_id": 1, "x": home_defender_x(frame_number, 25.0), "y": 5.0, "is_detected": True},
        {"player_id": 2, "x": home_defender_x(frame_number, 27.0), "y": -5.0, "is_detected": True},
        {"player_id": 5, "x": home_defender_x(frame_number, 26.0), "y": 15.0, "is_detected": False},
        {"player_id": 3, "x": -50.0, "y": 0.0, "is_detected": True},
        {"player_id": 4, "x": -10.0, "y": 0.0, "is_detected": True},
    ]
    frame = {
        "frame": frame_number,
        "period": 1,
        "ball_data": {"x": 10.0, "y": 0.0},
        "player_data": players,
    }
    return json.dumps(frame)


def fake_possessions(home_loss_danger_frame: int) -> pd.DataFrame:
    rows = [
        (10, 40, 100, "Home", "pass_reception", "left_to_right", "pass", 0, 1),
        (HOME_LOSS_FRAME, home_loss_danger_frame, 200, "Away", "recovery", "right_to_left", "shot", 0, 5),
        (AWAY_LOSS_FRAME, 150, 100, "Home", "pass_interception", "left_to_right", "pass", 0, 10),
    ]
    columns = [
        "frame_start",
        "frame_end",
        "team_id",
        "team_shortname",
        "start_type",
        "attacking_side",
        "end_type",
        "minute_start",
        "second_start",
    ]
    table = pd.DataFrame(rows, columns=columns)
    table["event_type"] = "player_possession"
    table["period"] = 1
    table["first_player_possession_in_team_possession"] = True
    table["penalty_area_end"] = [False, False, True]
    table["lead_to_shot"] = False
    return table


def write_fake_match(directory, home_loss_danger_frame: int):
    match_directory = directory / "matches" / "77"
    match_directory.mkdir(parents=True)
    (match_directory / "77_match.json").write_text(json.dumps(fake_metadata()))
    lines = [fake_tracking_line(frame_number) for frame_number in range(FRAME_COUNT)]
    (match_directory / "77_tracking_extrapolated.jsonl").write_text("\n".join(lines) + "\n")
    possessions = fake_possessions(home_loss_danger_frame)
    possessions.to_csv(match_directory / "77_dynamic_events.csv", index=False)
    return match_directory


def test_the_loss_with_the_most_seen_defenders_who_could_have_stopped_the_danger_is_picked(tmp_path):
    match_directory = write_fake_match(tmp_path, home_loss_danger_frame=95)
    moment = best_counter([match_directory], RecoverySettings())
    assert moment.loss.frame_number == HOME_LOSS_FRAME
    assert moment.could_have_stopped == 2


def test_a_loss_whose_danger_comes_after_the_window_is_not_picked(tmp_path):
    match_directory = write_fake_match(tmp_path, home_loss_danger_frame=120)
    moment = best_counter([match_directory], RecoverySettings())
    assert moment.loss.frame_number == AWAY_LOSS_FRAME
    assert moment.could_have_stopped == 1


def test_the_title_names_the_match_the_clock_the_danger_and_the_counts(tmp_path):
    match_directory = write_fake_match(tmp_path, home_loss_danger_frame=95)
    moment = best_counter([match_directory], RecoverySettings())
    assert moment.title_lines == [
        "Match 77. Home lose the ball at 0:05; Away shoot 4.5 s later.",
        "3 of the 3 Home players caught upfield could have been back goal-side of the ball by then "
        "(1 off camera). 0 got there.",
    ]


def possessions_table(rows: list[tuple]) -> pd.DataFrame:
    columns = [
        "frame_start",
        "frame_end",
        "team_id",
        "team_shortname",
        "start_type",
        "attacking_side",
        "end_type",
        "minute_start",
        "second_start",
    ]
    table = pd.DataFrame(rows, columns=columns)
    table["event_type"] = "player_possession"
    table["period"] = 1
    table["first_player_possession_in_team_possession"] = True
    table["penalty_area_end"] = False
    table["lead_to_shot"] = False
    return table


def write_match_files(directory, match_id: str, lines: list[str], possessions: pd.DataFrame):
    match_directory = directory / "matches" / match_id
    match_directory.mkdir(parents=True)
    metadata = fake_metadata()
    metadata_text = json.dumps(metadata)
    metadata_path = match_directory / f"{match_id}_match.json"
    metadata_path.write_text(metadata_text)
    tracking_text = "\n".join(lines) + "\n"
    tracking_path = match_directory / f"{match_id}_tracking_extrapolated.jsonl"
    tracking_path.write_text(tracking_text)
    events_path = match_directory / f"{match_id}_dynamic_events.csv"
    possessions.to_csv(events_path, index=False)
    return match_directory


def calm_tracking_line(frame_number: int) -> str:
    step = max(frame_number - 20, 0) * 0.5
    players = [
        {"player_id": 1, "x": 15.0 - step, "y": 5.0, "is_detected": True},
        {"player_id": 2, "x": 16.0 - step, "y": -5.0, "is_detected": True},
        {"player_id": 5, "x": 20.0, "y": 15.0, "is_detected": False},
        {"player_id": 3, "x": -50.0, "y": 0.0, "is_detected": True},
        {"player_id": 4, "x": -20.0, "y": 0.0, "is_detected": True},
    ]
    frame = {"frame": frame_number, "period": 1, "ball_data": {"x": 10.0, "y": 0.0}, "player_data": players}
    return json.dumps(frame)


def write_calm_match(directory):
    lines = [calm_tracking_line(frame_number) for frame_number in range(FRAME_COUNT)]
    rows = [
        (5, 15, 100, "Home", "pass_reception", "left_to_right", "pass", 0, 0),
        (20, 90, 200, "Away", "recovery", "right_to_left", "pass", 0, 2),
        (110, 125, 100, "Home", "pass_reception", "left_to_right", "pass", 0, 11),
        (130, 180, 200, "Away", "recovery", "right_to_left", "pass", 0, 13),
    ]
    possessions = possessions_table(rows)
    return write_match_files(directory, "88", lines, possessions)


def test_got_back_picks_a_calm_loss_where_no_seen_defender_missed_and_most_got_back(tmp_path):
    match_directory = write_calm_match(tmp_path)
    settings = RecoverySettings()
    picker = MOMENT_PICKERS["got-back"]
    moment = picker([match_directory], settings)
    assert moment.loss.frame_number == 20
    assert moment.danger_kind == ""
    assert moment.title_lines == [
        "Match 88. Home lose the ball at 0:02; Away get no shot or box entry in the next 8.0 s.",
        "3 of the 3 Home players caught upfield could have been back goal-side of the ball by then "
        "(1 off camera). 2 got there.",
    ]


def too_fast_tracking_line(frame_number: int) -> str:
    players = [
        {"player_id": 1, "x": 35.0, "y": 5.0, "is_detected": True},
        {"player_id": 2, "x": 36.0, "y": -5.0, "is_detected": True},
        {"player_id": 5, "x": 37.0, "y": 15.0, "is_detected": False},
        {"player_id": 3, "x": -50.0, "y": 0.0, "is_detected": True},
        {"player_id": 4, "x": -20.0, "y": 0.0, "is_detected": True},
    ]
    frame = {"frame": frame_number, "period": 1, "ball_data": {"x": 10.0, "y": 0.0}, "player_data": players}
    return json.dumps(frame)


def write_too_fast_match(directory):
    lines = [too_fast_tracking_line(frame_number) for frame_number in range(FRAME_COUNT)]
    rows = [
        (5, 15, 100, "Home", "pass_reception", "left_to_right", "pass", 0, 0),
        (20, 30, 200, "Away", "recovery", "right_to_left", "shot", 0, 2),
        (60, 90, 100, "Home", "pass_reception", "left_to_right", "pass", 0, 6),
        (95, 98, 200, "Away", "pass_reception", "right_to_left", "pass", 0, 9),
        (100, 110, 100, "Home", "recovery", "left_to_right", "shot", 0, 10),
        (140, 170, 200, "Away", "pass_reception", "right_to_left", "pass", 0, 14),
    ]
    possessions = possessions_table(rows)
    return write_match_files(directory, "99", lines, possessions)


def test_too_fast_picks_a_far_counter_where_nobody_could_be_back_and_most_are_seen(tmp_path):
    match_directory = write_too_fast_match(tmp_path)
    settings = RecoverySettings()
    picker = MOMENT_PICKERS["too-fast"]
    moment = picker([match_directory], settings)
    assert moment.loss.frame_number == 20
    assert moment.title_lines == [
        "Match 99. Home lose the ball at 0:02; Away shoot 1.0 s later.",
        "0 of the 3 Home players caught upfield could have been back goal-side of the ball by then "
        "(1 off camera). 0 got there.",
    ]
