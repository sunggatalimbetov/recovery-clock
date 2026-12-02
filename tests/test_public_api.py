import numpy as np

import recovery_clock


def tiny_match_positions(frame_count: int) -> tuple[np.ndarray, np.ndarray]:
    player_x = np.zeros((frame_count, 3), dtype=np.float32)
    player_y = np.zeros((frame_count, 3), dtype=np.float32)
    player_x[:, 0] = -40.0
    player_x[:, 1] = 0.0
    player_x[:, 2] = 5.0
    player_y[:, 2] = 10.0
    player_x[10:, 1] = np.linspace(0.0, -15.0, frame_count - 10, dtype=np.float32)
    return player_x, player_y


def tiny_match() -> recovery_clock.MatchTracking:
    frame_count = 40
    frames = np.arange(frame_count)
    periods = np.ones(frame_count, dtype=np.int8)
    ball_x = np.full(frame_count, -10.0, dtype=np.float32)
    ball_y = np.zeros(frame_count, dtype=np.float32)
    player_x, player_y = tiny_match_positions(frame_count)
    player_ids = np.array([1, 2, 3])
    player_detected = np.ones((frame_count, 3), dtype=bool)
    player_team_ids = np.array([100, 100, 200])
    goalkeeper_mask = np.array([True, False, False])
    return recovery_clock.MatchTracking(
        match_id="tiny",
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


def test_top_level_package_runs_transition_recovery_alone():
    match = tiny_match()
    loss = recovery_clock.PossessionLoss(
        frame_number=10,
        period=1,
        losing_team_id=100,
        window_end_frame=39,
    )
    settings = recovery_clock.RecoverySettings()
    records = recovery_clock.match_recovery_records(match, [loss], {(1, 100): 1.0}, settings)
    outcomes = recovery_clock.match_loss_outcomes(match, [loss], {(1, 100): 1.0}, settings)
    assert len(outcomes) == 1
    assert len(records) == 1
    assert records.iloc[0]["player_id"] == 2
    assert np.isfinite(records.iloc[0]["actual_time"])
    reach_times = np.array([1.2, 2.5])
    elapsed = np.array([0.0, 1.5, 3.0])
    counts = recovery_clock.goal_side_counts(reach_times, elapsed)
    assert counts.tolist() == [0, 1, 2]
    assert recovery_clock.kth_recovery_time(reach_times, 2) == 2.5


def test_top_level_package_runs_off_ball_reachability_alone():
    match = tiny_match()
    run = recovery_clock.OffBallRun(
        run_id="run-1",
        period=1,
        frame_start=10,
        critical_frame=20,
        runner_id=3,
        attacking_team_id=200,
    )
    settings = recovery_clock.RunReachSettings()
    verdicts = recovery_clock.match_run_verdicts(match, [run], settings)
    assert len(verdicts) == 1
    assert verdicts.iloc[0]["verdict"] in {
        recovery_clock.TRACKED,
        recovery_clock.UNREACHABLE,
        recovery_clock.COACHABLE,
    }
    positions = np.array([[0.0, 0.0]])
    velocities = np.array([[0.0, 0.0]])
    top_speeds = np.array([settings.top_speed])
    caps = recovery_clock.speed_caps(velocities, top_speeds)
    lens = recovery_clock.reachable_lens(positions, velocities, caps, 1.0, 0.0, settings)
    target = np.array([0.0, 0.0])
    distance = recovery_clock.distance_to_lens(target, lens)
    assert distance[0] == 0.0
