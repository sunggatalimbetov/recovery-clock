from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import patches

from recovery_clock.runreach.lens import (
    ReachLens,
    RunReachSettings,
    inside_disc,
    reachable_lens,
    reaction_budgets,
    speed_caps,
)
from recovery_clock.runreach.verdicts import (
    COACHABLE,
    OffBallRun,
    RunMoment,
    build_run_moment,
    frame_indices,
    match_run_verdicts,
    smooth_match_2d,
)
from recovery_clock.skillcorner_adapter import (
    MatchSession,
    load_match_off_ball_runs,
    open_match_session,
    pitch_half_dimensions,
    player_short_names,
    team_short_names,
)

DEFENDING_COLOUR = "#1f5fa8"
ATTACKING_COLOUR = "#c8402f"
BEST_LENS_COLOUR = "#257de0"
NEAREST_LENS_COLOUR = "#f47230"
PITCH_LINE_COLOUR = "#8d99a6"
PITCH_FILL_COLOUR = "#f6f8f6"
GUESSED_COLOUR = "#b0b0b0"
TEXT_COLOUR = "#1f1f1f"
MUTED_TEXT_COLOUR = "#5c6670"
MINIMUM_SHOWCASE_HORIZON_SECONDS = 1.2
LENS_BOUNDARY_SAMPLES = 360
VELOCITY_ARROW_SECONDS = 0.6
ZOOM_PADDING_METRES = 7.0


@dataclass(frozen=True)
class RunClipView:
    run: OffBallRun
    moment: RunMoment
    best_defender_id: int
    nearest_defender_id: int
    best_budget: float
    nearest_budget: float
    actual_gap: float
    budgets: np.ndarray
    lens: ReachLens
    player_names: dict[int, str]
    title: str
    pitch_half_dimensions: tuple[float, float]
    reach_distance: float


def circle_points(centre: np.ndarray, radius: float, sample_count: int) -> np.ndarray:
    angles = np.linspace(0.0, 2.0 * np.pi, sample_count, endpoint=False)
    cosines = np.cos(angles)
    sines = np.sin(angles)
    unit_circle = np.column_stack([cosines, sines])
    offsets = unit_circle * radius
    return centre + offsets


def arc_inside_other_disc(
    centre: np.ndarray, radius: float, other_centre: np.ndarray, other_radius: float, sample_count: int
) -> np.ndarray:
    ring = circle_points(centre, radius, sample_count)
    repeated_centres = np.repeat(other_centre[None, :], sample_count, axis=0)
    repeated_radii = np.full(sample_count, other_radius)
    inside = inside_disc(ring, repeated_centres, repeated_radii)
    return ring[inside]


def lens_polygon(lens: ReachLens, index: int, sample_count: int = LENS_BOUNDARY_SAMPLES) -> np.ndarray:
    drift_centre = lens.drift_centres[index]
    drift_radius = float(lens.drift_radii[index])
    sprint_centre = lens.sprint_centres[index]
    sprint_radius = float(lens.sprint_radii[index])
    kept_drift = arc_inside_other_disc(drift_centre, drift_radius, sprint_centre, sprint_radius, sample_count)
    kept_sprint = arc_inside_other_disc(
        sprint_centre, sprint_radius, drift_centre, drift_radius, sample_count
    )
    boundary = np.vstack([kept_drift, kept_sprint])
    if len(boundary) == 0:
        return np.empty((0, 2), dtype=float)
    centroid = boundary.mean(axis=0)
    angles = np.arctan2(boundary[:, 1] - centroid[1], boundary[:, 0] - centroid[0])
    return boundary[np.argsort(angles)]


def candidate_runs_table(verdicts: pd.DataFrame) -> pd.DataFrame:
    seen_all = (
        verdicts["runner_seen_at_start"]
        & verdicts["runner_seen_at_end"]
        & verdicts["responsible_seen_at_start"]
        & verdicts["responsible_seen_at_end"]
        & verdicts["closest_seen_at_start"]
    )
    qualifies = (
        (verdicts["verdict"] == COACHABLE)
        & verdicts["targeted"]
        & (verdicts["horizon_seconds"] >= MINIMUM_SHOWCASE_HORIZON_SECONDS)
        & seen_all
        & (verdicts["nearest_start_defender_id"] != verdicts["best_defender_id"])
        & verdicts["nearest_start_budget"].isna()
    )
    return verdicts[qualifies]


def match_clock_label(frame_number: int, period: int, frame_rate: float) -> str:
    period_offset = 45 * 60 if period == 2 else 0
    total_seconds = period_offset + round(frame_number / frame_rate)
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    return f"{minutes}:{seconds:02d}"


def run_title(session: MatchSession, run: OffBallRun, row: pd.Series, moment: RunMoment) -> str:
    teams = team_short_names(session)
    attacking_name = teams.get(run.attacking_team_id, str(run.attacking_team_id))
    defending_ids = [team_id for team_id in teams if team_id != run.attacking_team_id]
    defending_name = teams[defending_ids[0]] if defending_ids else "Defending team"
    clock = match_clock_label(run.frame_start, run.period, session.tracking.frame_rate)
    subtype = run.subtype.replace("_", " ") if run.subtype else "off-ball run"
    seen_both = moment.seen_at_start & moment.seen_at_end
    guessed_mask = ~seen_both
    guessed_count = int(guessed_mask.sum())
    horizon = float(row["horizon_seconds"])
    budget = float(row["reaction_budget"])
    line_one = (
        f"B. Off-ball run (runreach): Match {session.tracking.match_id}, {clock}: "
        f"{attacking_name} {subtype} ({horizon:.1f} s horizon)."
    )
    line_two = (
        f"Nearest {defending_name} defender at run start cannot reach within 3 m; "
        f"best-placed defender has {budget:.2f} s reaction budget ({guessed_count} guessed)."
    )
    return f"{line_one}\n{line_two}"


def build_run_clip_view(
    session: MatchSession, run: OffBallRun, row: pd.Series, settings: RunReachSettings
) -> RunClipView:
    smoothed = smooth_match_2d(session.tracking, settings)
    indices = frame_indices(session.tracking, run)
    if indices is None:
        raise ValueError(f"run {run.run_id} frames out of range")
    moment = build_run_moment(smoothed, run, indices, {}, settings)
    if not isinstance(moment, RunMoment):
        raise ValueError(f"run {run.run_id} could not be reconstructed: {moment}")
    caps = speed_caps(moment.onset_velocities, moment.top_speeds, settings.speed_margin)
    lens = reachable_lens(
        moment.onset_positions, moment.onset_velocities, caps, moment.horizon_seconds, 0.0, settings
    )
    budgets = reaction_budgets(
        moment.runner_critical,
        moment.onset_positions,
        moment.onset_velocities,
        moment.top_speeds,
        moment.horizon_seconds,
        settings,
    )
    names = player_short_names(session)
    dimensions = pitch_half_dimensions(session)
    title = run_title(session, run, row, moment)
    return RunClipView(
        run=run,
        moment=moment,
        best_defender_id=int(row["best_defender_id"]),
        nearest_defender_id=int(row["nearest_start_defender_id"]),
        best_budget=float(row["reaction_budget"]),
        nearest_budget=float(row["nearest_start_budget"]),
        actual_gap=float(row["actual_gap"]),
        budgets=budgets,
        lens=lens,
        player_names=names,
        title=title,
        pitch_half_dimensions=dimensions,
        reach_distance=settings.reach_distance,
    )


def pick_best_run_candidate(
    match_directories: list[Path], settings: RunReachSettings
) -> tuple[MatchSession, OffBallRun, pd.Series]:
    best_key: tuple[float, str, str] | None = None
    best_choice: tuple[MatchSession, OffBallRun, pd.Series] | None = None
    for match_directory in match_directories:
        session = open_match_session(match_directory)
        runs = load_match_off_ball_runs(match_directory)
        run_lookup = {run.run_id: run for run in runs}
        verdicts = match_run_verdicts(session.tracking, runs, settings)
        candidates = candidate_runs_table(verdicts)
        for _, row in candidates.iterrows():
            key = (-float(row["reaction_budget"]), str(row["match_id"]), str(row["run_id"]))
            if best_key is None or key < best_key:
                best_key = key
                best_choice = (session, run_lookup[str(row["run_id"])], row)
    if best_choice is None:
        raise ValueError("no qualifying off-ball run found in data directories")
    return best_choice


def best_run_moment(match_directories: list[Path], settings: RunReachSettings) -> RunClipView:
    session, run, row = pick_best_run_candidate(match_directories, settings)
    return build_run_clip_view(session, run, row, settings)


def draw_run_pitch_outline(axis: plt.Axes, half_length: float, half_width: float) -> None:
    turf = patches.Rectangle(
        (-half_length, -half_width),
        2 * half_length,
        2 * half_width,
        facecolor=PITCH_FILL_COLOUR,
        edgecolor=PITCH_LINE_COLOUR,
        linewidth=1.1,
        zorder=0,
    )
    axis.add_patch(turf)
    axis.plot([0, 0], [-half_width, half_width], color=PITCH_LINE_COLOUR, linewidth=1.0, zorder=1)
    centre_circle = patches.Circle(
        (0.0, 0.0), 9.15, facecolor="none", edgecolor=PITCH_LINE_COLOUR, linewidth=0.9, zorder=1
    )
    axis.add_patch(centre_circle)
    for goal_line in (-half_length, half_length):
        box_edge = goal_line - np.sign(goal_line) * 16.5
        axis.plot(
            [goal_line, box_edge, box_edge, goal_line],
            [-20.16, -20.16, 20.16, 20.16],
            color=PITCH_LINE_COLOUR,
            linewidth=1.0,
            zorder=1,
        )
    axis.set_aspect("equal")
    axis.axis("off")


def run_focus_points(view: RunClipView) -> np.ndarray:
    best_index = defender_index(view, view.best_defender_id)
    nearest_index = defender_index(view, view.nearest_defender_id)
    best_polygon = lens_polygon(view.lens, best_index)
    nearest_polygon = lens_polygon(view.lens, nearest_index)
    target = view.moment.runner_critical
    ring_box = np.array(
        [
            [target[0] - view.reach_distance, target[1] - view.reach_distance],
            [target[0] + view.reach_distance, target[1] + view.reach_distance],
            view.moment.runner_onset,
            view.moment.onset_positions[best_index],
            view.moment.onset_positions[nearest_index],
        ],
        dtype=float,
    )
    parts = [ring_box]
    if len(best_polygon) > 0:
        parts.append(best_polygon)
    if len(nearest_polygon) > 0:
        parts.append(nearest_polygon)
    return np.vstack(parts)


def clamped_span(low: float, high: float, minimum_span: float, bound: float) -> tuple[float, float]:
    centre = 0.5 * (low + high)
    half_span = max(0.5 * (high - low), 0.5 * minimum_span)
    lower = max(-bound - 2.0, centre - half_span)
    upper = min(bound + 2.0, lower + 2.0 * half_span)
    lower = max(-bound - 2.0, upper - 2.0 * half_span)
    return lower, upper


def zoom_run_pitch(axis: plt.Axes, view: RunClipView) -> None:
    half_length, half_width = view.pitch_half_dimensions
    points = run_focus_points(view)
    x_low, x_high = clamped_span(
        float(points[:, 0].min()) - ZOOM_PADDING_METRES,
        float(points[:, 0].max()) + ZOOM_PADDING_METRES,
        46.0,
        half_length,
    )
    y_low, y_high = clamped_span(
        float(points[:, 1].min()) - ZOOM_PADDING_METRES,
        float(points[:, 1].max()) + ZOOM_PADDING_METRES,
        30.0,
        half_width,
    )
    axis.set_xlim(x_low, x_high)
    axis.set_ylim(y_low, y_high)


def draw_velocity_arrows(axis: plt.Axes, view: RunClipView) -> None:
    best_index = defender_index(view, view.best_defender_id)
    nearest_index = defender_index(view, view.nearest_defender_id)
    for index, colour in ((best_index, BEST_LENS_COLOUR), (nearest_index, NEAREST_LENS_COLOUR)):
        start = view.moment.onset_positions[index]
        velocity = view.moment.onset_velocities[index]
        tip = start + velocity * VELOCITY_ARROW_SECONDS
        axis.annotate(
            "",
            xy=(float(tip[0]), float(tip[1])),
            xytext=(float(start[0]), float(start[1])),
            arrowprops={"arrowstyle": "->", "color": colour, "lw": 2.0, "shrinkA": 3, "shrinkB": 0},
            zorder=5,
        )


def defender_index(view: RunClipView, player_id: int) -> int:
    matches = np.flatnonzero(view.moment.defender_ids == player_id)
    return int(matches[0])


def draw_lenses_and_target(axis: plt.Axes, view: RunClipView) -> None:
    best_index = defender_index(view, view.best_defender_id)
    nearest_index = defender_index(view, view.nearest_defender_id)
    best_polygon = lens_polygon(view.lens, best_index)
    nearest_polygon = lens_polygon(view.lens, nearest_index)
    if len(best_polygon) > 0:
        best_patch = patches.Polygon(
            best_polygon,
            closed=True,
            facecolor=BEST_LENS_COLOUR,
            alpha=0.20,
            edgecolor=BEST_LENS_COLOUR,
            linewidth=1.6,
        )
        axis.add_patch(best_patch)
    if len(nearest_polygon) > 0:
        nearest_patch = patches.Polygon(
            nearest_polygon,
            closed=True,
            facecolor="none",
            edgecolor=NEAREST_LENS_COLOUR,
            linewidth=1.6,
            linestyle="--",
        )
        axis.add_patch(nearest_patch)
    target = view.moment.runner_critical
    reach_ring = patches.Circle(
        (float(target[0]), float(target[1])),
        view.reach_distance,
        facecolor="none",
        edgecolor=ATTACKING_COLOUR,
        linestyle=":",
        linewidth=1.4,
        zorder=4,
    )
    axis.add_patch(reach_ring)


def draw_run_paths(axis: plt.Axes, view: RunClipView) -> None:
    moment = view.moment
    seen = moment.seen_at_start & moment.seen_at_end
    for index in range(len(moment.defender_ids)):
        start = moment.onset_positions[index]
        end = moment.critical_positions[index]
        colour = DEFENDING_COLOUR if seen[index] else GUESSED_COLOUR
        axis.plot([start[0], end[0]], [start[1], end[1]], color=colour, linewidth=0.9, alpha=0.55)
        axis.scatter([start[0]], [start[1]], s=36, color=colour, edgecolor="white", zorder=3)
    runner_start = moment.runner_onset
    runner_end = moment.runner_critical
    axis.plot(
        [runner_start[0], runner_end[0]],
        [runner_start[1], runner_end[1]],
        color=ATTACKING_COLOUR,
        linewidth=2.0,
        zorder=4,
    )
    axis.scatter(
        [runner_start[0]], [runner_start[1]], s=44, color=ATTACKING_COLOUR, edgecolor="white", zorder=5
    )
    axis.scatter([runner_end[0]], [runner_end[1]], s=70, marker="*", color=ATTACKING_COLOUR, zorder=6)


def annotate_key_defenders(axis: plt.Axes, view: RunClipView) -> None:
    best_index = defender_index(view, view.best_defender_id)
    nearest_index = defender_index(view, view.nearest_defender_id)
    highlights = (("1", best_index, BEST_LENS_COLOUR), ("2", nearest_index, NEAREST_LENS_COLOUR))
    for label, index, colour in highlights:
        seen = bool(view.moment.seen_at_start[index] and view.moment.seen_at_end[index])
        marker_colour = colour if seen else GUESSED_COLOUR
        position = view.moment.onset_positions[index]
        axis.scatter(
            [position[0]],
            [position[1]],
            s=65,
            color=marker_colour,
            edgecolor="white",
            linewidth=1.2,
            zorder=5,
        )
        axis.annotate(
            label,
            (position[0], position[1]),
            xytext=(5, 4),
            textcoords="offset points",
            fontsize=9,
            fontweight="bold",
        )


def shown_defender_name(view: RunClipView, index: int) -> str:
    seen = bool(view.moment.seen_at_start[index] and view.moment.seen_at_end[index])
    if not seen:
        return "guessed (off camera)"
    player_id = int(view.moment.defender_ids[index])
    return view.player_names.get(player_id, str(player_id))


def shown_budget_indices(view: RunClipView) -> list[int]:
    nearest_index = defender_index(view, view.nearest_defender_id)
    finite_mask = np.isfinite(view.budgets)
    finite_indices = np.flatnonzero(finite_mask)
    reachable_indices = [int(index) for index in finite_indices]
    ordered = sorted(
        reachable_indices,
        key=lambda index: (-float(view.budgets[index]), int(view.moment.defender_ids[index])),
    )
    chosen = ordered[:4]
    if nearest_index not in chosen:
        chosen.append(nearest_index)
    return chosen


def budget_bar_colour(view: RunClipView, index: int, best_index: int, nearest_index: int) -> str:
    seen = bool(view.moment.seen_at_start[index] and view.moment.seen_at_end[index])
    if not seen:
        return GUESSED_COLOUR
    if index == best_index:
        return BEST_LENS_COLOUR
    if index == nearest_index:
        return NEAREST_LENS_COLOUR
    return DEFENDING_COLOUR


def budget_bar_label(view: RunClipView, index: int, best_index: int, nearest_index: int) -> str:
    name = shown_defender_name(view, index)
    if index == best_index:
        return f"1 {name}"
    if index == nearest_index:
        return f"2 {name}"
    return f"   {name}"


def annotate_budget_bars(axis: plt.Axes, view: RunClipView, chosen: list[int]) -> None:
    x_limit = max(view.moment.horizon_seconds * 1.28, 0.5)
    axis.set_xlim(0, x_limit)
    axis.margins(y=0.35)
    axis.spines[["top", "right"]].set_visible(False)
    axis.axvline(view.moment.horizon_seconds, color=MUTED_TEXT_COLOUR, linestyle=":", linewidth=1.1)
    axis.annotate(
        f"run ends ({view.moment.horizon_seconds:.1f} s)",
        (view.moment.horizon_seconds, 0.02),
        xycoords=("data", "axes fraction"),
        xytext=(-4, 2),
        textcoords="offset points",
        ha="right",
        fontsize=8,
        color=MUTED_TEXT_COLOUR,
    )
    for row_number, index in enumerate(chosen):
        budget = float(view.budgets[index])
        text = "cannot reach" if np.isnan(budget) else f"{budget:.2f} s"
        text_x = 0.03 if np.isnan(budget) else budget + 0.03
        text_colour = MUTED_TEXT_COLOUR if np.isnan(budget) else TEXT_COLOUR
        axis.text(text_x, row_number, text, va="center", fontsize=8.5, color=text_colour)


def draw_budget_bars(axis: plt.Axes, view: RunClipView) -> None:
    best_index = defender_index(view, view.best_defender_id)
    nearest_index = defender_index(view, view.nearest_defender_id)
    chosen = shown_budget_indices(view)
    labels = [budget_bar_label(view, index, best_index, nearest_index) for index in chosen]
    values = [0.0 if np.isnan(view.budgets[index]) else float(view.budgets[index]) for index in chosen]
    colours = [budget_bar_colour(view, index, best_index, nearest_index) for index in chosen]
    y_positions = np.arange(len(labels))
    axis.barh(y_positions, values, color=colours, height=0.38)
    axis.invert_yaxis()
    axis.set_yticks(y_positions, labels, fontsize=8.5)
    axis.set_xlabel("reaction budget before 3 m reach is lost (s)")
    annotate_budget_bars(axis, view, chosen)


def draw_run_legend(axis: plt.Axes, view: RunClipView) -> None:
    best_index = defender_index(view, view.best_defender_id)
    nearest_index = defender_index(view, view.nearest_defender_id)
    best_name = shown_defender_name(view, best_index)
    nearest_name = shown_defender_name(view, nearest_index)
    runner_seen = view.moment.runner_seen_at_start and view.moment.runner_seen_at_end
    runner_name = (
        view.player_names.get(view.run.runner_id, str(view.run.runner_id))
        if runner_seen
        else "guessed (off camera)"
    )
    lines = [
        f"Runner (*): {runner_name}",
        f"Actual gap at critical frame: {view.actual_gap:.1f} m",
        "",
        f"1  {best_name} (best-placed):",
        "   blue lens reaches 3 m ring",
        f"   reaction budget: {view.best_budget:.2f} s",
        "",
        f"2  {nearest_name} (nearest at start):",
        "   orange lens misses 3 m ring",
        "   reaction budget: cannot reach",
        "",
        "Arrows: momentum at run start",
        "Grey markers: guessed (off camera)",
    ]
    legend_text = "\n".join(lines)
    axis.axis("off")
    axis.text(
        0.0,
        0.5,
        legend_text,
        transform=axis.transAxes,
        ha="left",
        va="center",
        fontsize=8.5,
        color=TEXT_COLOUR,
        linespacing=1.35,
    )


def draw_run_row(axes: tuple[plt.Axes, plt.Axes, plt.Axes], view: RunClipView) -> None:
    pitch_axis, budget_axis, legend_axis = axes
    half_length, half_width = view.pitch_half_dimensions
    draw_run_pitch_outline(pitch_axis, half_length, half_width)
    draw_lenses_and_target(pitch_axis, view)
    draw_run_paths(pitch_axis, view)
    draw_velocity_arrows(pitch_axis, view)
    annotate_key_defenders(pitch_axis, view)
    zoom_run_pitch(pitch_axis, view)
    draw_budget_bars(budget_axis, view)
    draw_run_legend(legend_axis, view)
