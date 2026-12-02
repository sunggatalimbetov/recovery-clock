import numpy as np

from recovery_clock.debrief import (
    COACHABLE_RUN_BUCKET,
    RECOVERABLE_MISSED_BUCKET,
    STRUCTURALLY_EXPOSED_BUCKET,
    TIMELINE_COLUMNS,
    UNREACHABLE_RUN_BUCKET,
    WELL_RECOVERED_BUCKET,
    DebriefOptions,
    debrief_markdown,
    debrief_timeline_frame,
    match_debrief,
)
from recovery_clock.match_model import MatchTracking, PossessionLoss
from recovery_clock.runreach import OffBallRun


def synthetic_debrief_positions(frame_count: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    ball_x = np.full(frame_count, -5.0, dtype=np.float32)
    ball_x[80:110] = -40.0
    player_x = np.zeros((frame_count, 5), dtype=np.float32)
    player_y = np.zeros((frame_count, 5), dtype=np.float32)
    player_x[:, 0] = -48.0
    player_x[:, 1] = 2.0
    player_x[10:40, 1] = np.linspace(2.0, -10.0, 30, dtype=np.float32)
    player_x[40:, 1] = 2.0
    player_x[:, 2] = 4.0
    player_y[:, 2] = 6.0
    player_x[:, 3] = 4.0
    player_y[:, 3] = 32.0
    player_x[:, 4] = 2.5
    player_y[:, 4] = 0.5
    return ball_x, player_x, player_y


def synthetic_debrief_match(defender_seen: bool = True) -> MatchTracking:
    frame_count = 120
    frames = np.arange(frame_count)
    periods = np.ones(frame_count, dtype=np.int8)
    ball_x, player_x, player_y = synthetic_debrief_positions(frame_count)
    ball_y = np.zeros(frame_count, dtype=np.float32)
    player_ids = np.array([1, 2, 3, 4, 5])
    player_team_ids = np.array([100, 100, 200, 200, 200])
    goalkeeper_mask = np.array([True, False, False, False, False])
    player_detected = np.ones((frame_count, 5), dtype=bool)
    player_detected[:, 1] = defender_seen
    return MatchTracking(
        match_id="debrief-demo",
        frame_numbers=frames,
        frame_rate=10.0,
        periods=periods,
        ball_x=ball_x,
        ball_y=ball_y,
        player_ids=player_ids,
        player_x=player_x,
        player_y=player_y,
        player_detected=player_detected,
        player_team_ids=player_team_ids,
        goalkeeper_mask=goalkeeper_mask,
    )


def synthetic_losses() -> list[PossessionLoss]:
    well_recovered = PossessionLoss(frame_number=10, period=1, losing_team_id=100, window_end_frame=39)
    recoverable_missed = PossessionLoss(frame_number=50, period=1, losing_team_id=100, window_end_frame=74)
    structurally_exposed = PossessionLoss(frame_number=80, period=1, losing_team_id=100, window_end_frame=104)
    return [well_recovered, recoverable_missed, structurally_exposed]


def synthetic_runs() -> list[OffBallRun]:
    coachable = OffBallRun(
        run_id="run-coachable",
        period=1,
        frame_start=50,
        critical_frame=65,
        runner_id=3,
        attacking_team_id=200,
        subtype="behind",
        targeted=True,
    )
    unreachable = OffBallRun(
        run_id="run-unreachable",
        period=1,
        frame_start=80,
        critical_frame=90,
        runner_id=4,
        attacking_team_id=200,
        subtype="cross_receiver",
    )
    tracked = OffBallRun(
        run_id="run-tracked",
        period=1,
        frame_start=50,
        critical_frame=60,
        runner_id=5,
        attacking_team_id=200,
        subtype="support",
    )
    return [coachable, unreachable, tracked]


def debrief_options() -> DebriefOptions:
    player_names = {1: "Keeper", 2: "A. Defender", 3: "B. Runner", 4: "C. FarRunner", 5: "D. CloseRunner"}
    team_names = {100: "Home", 200: "Away"}
    return DebriefOptions(player_names=player_names, team_names=team_names)


def run_synthetic_debrief(defender_seen: bool) -> dict:
    match = synthetic_debrief_match(defender_seen=defender_seen)
    losses = synthetic_losses()
    runs = synthetic_runs()
    attack_signs = {(1, 100): 1.0, (1, 200): -1.0}
    options = debrief_options()
    return match_debrief(match, losses, attack_signs, runs, options)


def test_match_debrief_buckets_transitions_runs_and_builds_chronological_timeline():
    debrief = run_synthetic_debrief(defender_seen=True)
    transitions = debrief["transitions"]
    assert len(transitions[WELL_RECOVERED_BUCKET]) == 1
    assert len(transitions[RECOVERABLE_MISSED_BUCKET]) == 1
    assert len(transitions[STRUCTURALLY_EXPOSED_BUCKET]) == 1
    missed_moment = transitions[RECOVERABLE_MISSED_BUCKET][0]
    assert missed_moment["seen_missed_defenders"][0]["player_name"] == "A. Defender"
    assert "A. Defender" in missed_moment["summary"]
    run_buckets = debrief["off_ball_runs"]
    assert len(run_buckets[COACHABLE_RUN_BUCKET]) == 1
    assert len(run_buckets[UNREACHABLE_RUN_BUCKET]) == 1
    assert debrief["summary"]["tracked_runs"] == 1
    assert run_buckets[COACHABLE_RUN_BUCKET][0]["best_defender_name"] == "A. Defender"


def test_match_debrief_hides_guessed_player_names_per_adr_0007():
    debrief = run_synthetic_debrief(defender_seen=False)
    missed_moment = debrief["transitions"][RECOVERABLE_MISSED_BUCKET][0]
    assert missed_moment["seen_missed_defenders"] == []
    assert missed_moment["guessed_count"] == 1
    assert (
        debrief["summary"]["guessed_transition_defenders"],
        debrief["summary"]["guessed_runs"],
    ) == (3, 2)
    assert "A. Defender" not in missed_moment["summary"]
    coachable_run = debrief["off_ball_runs"][COACHABLE_RUN_BUCKET][0]
    assert coachable_run["best_defender_id"] is None
    assert coachable_run["best_defender_name"] is None
    assert "A. Defender" not in coachable_run["summary"]
    markdown = debrief_markdown(debrief)
    assert "A. Defender" not in markdown
    timeline = debrief_timeline_frame(debrief)
    mentions_defender = timeline["summary"].str.contains("A. Defender")
    assert not mentions_defender.any()


def test_match_debrief_has_sportscode_csv_columns_and_no_player_rankings_per_adr_0014():
    debrief = run_synthetic_debrief(defender_seen=True)
    timeline = debrief_timeline_frame(debrief)
    assert timeline.columns.tolist() == list(TIMELINE_COLUMNS)
    assert len(timeline) == 5
    assert timeline["start_seconds"].is_monotonic_increasing
    assert (timeline["end_seconds"] > timeline["start_seconds"]).all()
    forbidden_keys = {"player_rankings", "player_scores", "player_ratings", "leaderboard"}
    assert forbidden_keys.isdisjoint(debrief.keys())
    markdown = debrief_markdown(debrief)
    assert "## Transitions" in markdown
    assert "## Off-Ball Runs" in markdown


def test_match_debrief_handles_empty_inputs_and_default_options():
    match = synthetic_debrief_match(defender_seen=True)
    debrief = match_debrief(match, [], {(1, 100): 1.0}, [])
    timeline = debrief_timeline_frame(debrief)
    assert timeline.columns.tolist() == list(TIMELINE_COLUMNS)
    assert timeline.empty
    assert debrief["summary"]["timeline_events"] == 0
    losses = [synthetic_losses()[1]]
    default_debrief = match_debrief(match, losses, {(1, 100): 1.0}, [])
    missed = default_debrief["transitions"][RECOVERABLE_MISSED_BUCKET][0]
    assert missed["losing_team"] == "Team 100"
    assert missed["seen_missed_defenders"][0]["player_name"] == "Player 2"
