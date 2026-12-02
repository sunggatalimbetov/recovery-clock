import matplotlib
import matplotlib.pyplot as plt
import numpy as np

from recovery_clock.proof_figure_cli import render_proof, render_two_panel_proof
from recovery_clock.run_figure import (
    GUESSED_COLOUR,
    RunClipView,
    budget_bar_colour,
    draw_run_row,
    lens_polygon,
)
from recovery_clock.runreach.lens import (
    ReachLens,
    RunReachSettings,
    inside_lens,
    reachable_lens,
    reaction_budgets,
)
from recovery_clock.runreach.verdicts import OffBallRun, RunMoment


def sample_transition_evidence() -> dict:
    return {
        "matches": 14,
        "achieved_recoveries": 1626,
        "settings": {"rival_constant_speed": 5.5, "rival_reaction_time": 0.0},
        "methods": {
            "envelope": {
                "violation_rate": {"mean": 0.0123, "ci_low": 0.006, "ci_high": 0.019},
                "mean_slack_seconds": {"mean": 1.49, "ci_low": 1.39, "ci_high": 1.59},
            },
            "constant_speed": {
                "violation_rate": {"mean": 0.024, "ci_low": 0.013, "ci_high": 0.036},
                "mean_slack_seconds": {"mean": 1.77, "ci_low": 1.67, "ci_high": 1.87},
            },
            "time_to_intercept": {
                "violation_rate": {"mean": 0.144, "ci_low": 0.120, "ci_high": 0.166},
                "mean_slack_seconds": {"mean": 1.40, "ci_low": 1.27, "ci_high": 1.53},
            },
            "top_speed": {
                "violation_rate": {"mean": 0.0, "ci_low": 0.0, "ci_high": 0.0},
                "mean_slack_seconds": {"mean": 2.24, "ci_low": 2.14, "ci_high": 2.34},
            },
        },
    }


def sample_runreach_evidence() -> dict:
    return {
        "matches": 14,
        "headline": {
            "soundness": {
                "defender_pairs": 69674,
                "ours_pair_soundness": 0.9892,
                "drift_disc_pair_soundness": 0.9898,
                "speed_disc_pair_soundness": 0.9994,
                "unravel_pair_soundness": 0.8230,
            },
            "unreachable_of_free": {
                "free_runs": 4724,
                "ours": {"mean": 0.229, "ci_low": 0.211, "ci_high": 0.249},
                "drift_disc": {"mean": 0.214, "ci_low": 0.197, "ci_high": 0.233},
                "speed_disc": {"mean": 0.107, "ci_low": 0.090, "ci_high": 0.127},
                "unravel": {"mean": 0.403, "ci_low": 0.383, "ci_high": 0.427},
            },
        },
    }


def synthetic_run_moment(nearest_seen_at_end: bool, settings: RunReachSettings) -> RunMoment:
    positions = np.array([[0.0, 0.0], [18.0, 12.0], [2.0, -3.0]], dtype=float)
    velocities = np.array([[3.0, 0.0], [-4.0, 0.0], [1.0, 0.0]], dtype=float)
    top_speeds = np.full(3, settings.top_speed)
    horizon = 1.5
    target = np.array([6.0, 0.0], dtype=float)
    defender_ids = np.array([10, 20, 30])
    goalkeeper = np.array([False, False, False])
    runner_onset = np.array([4.0, 0.0], dtype=float)
    seen_at_start = np.array([True, True, False])
    seen_at_end = np.array([True, nearest_seen_at_end, True])
    return RunMoment(
        defender_ids=defender_ids,
        goalkeeper=goalkeeper,
        onset_positions=positions,
        onset_velocities=velocities,
        critical_positions=positions + velocities * horizon,
        top_speeds=top_speeds,
        runner_onset=runner_onset,
        runner_critical=target,
        seen_at_start=seen_at_start,
        seen_at_end=seen_at_end,
        runner_seen_at_start=True,
        runner_seen_at_end=True,
        horizon_seconds=horizon,
    )


def synthetic_run_clip_view(nearest_seen_at_end: bool = True) -> RunClipView:
    settings = RunReachSettings()
    moment = synthetic_run_moment(nearest_seen_at_end, settings)
    lens = reachable_lens(
        moment.onset_positions,
        moment.onset_velocities,
        moment.top_speeds,
        moment.horizon_seconds,
        0.0,
        settings,
    )
    budgets = reaction_budgets(
        moment.runner_critical,
        moment.onset_positions,
        moment.onset_velocities,
        moment.top_speeds,
        moment.horizon_seconds,
        settings,
    )
    run = OffBallRun("r1", 1, 0, 15, 99, 2, "behind", True, False)
    names = {10: "Seen Best", 20: "Seen Nearest", 30: "Secret Guessed", 99: "Fast Runner"}
    return RunClipView(
        run=run,
        moment=moment,
        best_defender_id=10,
        nearest_defender_id=20,
        best_budget=float(budgets[0]),
        nearest_budget=float("nan"),
        actual_gap=4.5,
        budgets=budgets,
        lens=lens,
        player_names=names,
        title="B. Off-ball run",
        pitch_half_dimensions=(52.5, 34.0),
        reach_distance=settings.reach_distance,
    )


def test_lens_polygon_stays_inside_reachable_lens() -> None:
    settings = RunReachSettings()
    positions = np.array([[0.0, 0.0]], dtype=float)
    velocities = np.array([[4.0, 1.0]], dtype=float)
    caps = np.array([7.9], dtype=float)
    lens = reachable_lens(positions, velocities, caps, 1.5, 0.0, settings)
    polygon = lens_polygon(lens, 0)
    assert len(polygon) > 50
    point_count = len(polygon)
    repeated_drift = np.repeat(lens.drift_centres, point_count, axis=0)
    repeated_sprint = np.repeat(lens.sprint_centres, point_count, axis=0)
    drift_radii = np.full(point_count, lens.drift_radii[0])
    sprint_radii = np.full(point_count, lens.sprint_radii[0])
    repeated_lens = ReachLens(
        drift_centres=repeated_drift,
        drift_radii=drift_radii,
        sprint_centres=repeated_sprint,
        sprint_radii=sprint_radii,
    )
    inside_flags = inside_lens(polygon, repeated_lens)
    assert bool(inside_flags.all())


def test_run_row_never_names_guessed_defenders() -> None:
    matplotlib.use("Agg")
    view = synthetic_run_clip_view(nearest_seen_at_end=False)
    figure, axes = plt.subplots(1, 3, figsize=(16, 5))
    draw_run_row((axes[0], axes[1], axes[2]), view)
    all_texts = [text.get_text() for axis in axes for text in axis.texts]
    tick_texts = [label.get_text() for label in axes[1].get_yticklabels()]
    combined = "\n".join(all_texts + tick_texts)
    assert "Secret Guessed" not in combined
    assert "Seen Nearest" not in combined
    assert "Seen Best" in combined
    assert "guessed (off camera)" in combined
    assert budget_bar_colour(view, 1, 0, 1) == GUESSED_COLOUR
    plt.close(figure)


def test_two_panel_proof_figure_renders_both_axes() -> None:
    matplotlib.use("Agg")
    transition_evidence = sample_transition_evidence()
    runreach_evidence = sample_runreach_evidence()
    single = render_proof(transition_evidence)
    assert len(single.axes) == 1
    plt.close(single)
    combined = render_two_panel_proof(transition_evidence, runreach_evidence)
    assert len(combined.axes) == 2
    plt.close(combined)
