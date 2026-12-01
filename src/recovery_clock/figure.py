from dataclasses import dataclass

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from recovery_clock.attack_direction import AttackDirection
from recovery_clock.match_model import MatchTracking
from recovery_clock.record_measures import could_be_back_counts, seen_at_both, was_back_counts

DEFENDING_COLOUR = "#1f5fa8"
ATTACKING_COLOUR = "#c8402f"
BALL_COLOUR = "#222222"
POSSIBLE_COLOUR = "#7a9cc6"
ACTUAL_COLOUR = "#c8402f"
PITCH_LINE_COLOUR = "#9aa5b1"
GUESSED_COLOUR = "#b0b0b0"


@dataclass(frozen=True)
class MomentView:
    match: MatchTracking
    start_index: int
    end_index: int
    attack_direction: AttackDirection
    losing_team_id: int
    records: pd.DataFrame
    title: str
    player_names: dict[int, str]
    danger_seconds: float
    danger_label: str


def draw_pitch(axis: plt.Axes, half_length: float, half_width: float) -> None:
    outline_x = [-half_length, half_length, half_length, -half_length, -half_length]
    outline_y = [-half_width, -half_width, half_width, half_width, -half_width]
    axis.plot(outline_x, outline_y, color=PITCH_LINE_COLOUR, linewidth=1)
    axis.plot([0, 0], [-half_width, half_width], color=PITCH_LINE_COLOUR, linewidth=1)
    for goal_line in (-half_length, half_length):
        box_edge = goal_line - np.sign(goal_line) * 16.5
        axis.plot(
            [goal_line, box_edge, box_edge, goal_line],
            [-20.16, -20.16, 20.16, 20.16],
            color=PITCH_LINE_COLOUR,
        )
    axis.set_xlim(-half_length - 2, half_length + 2)
    axis.set_ylim(-half_width - 2, half_width + 2)
    axis.set_aspect("equal")
    axis.axis("off")


def team_columns(match: MatchTracking, team_id: int, same_team: bool) -> np.ndarray:
    is_team = (match.player_team_ids == team_id) == same_team
    return np.flatnonzero(is_team)


def draw_players(axis: plt.Axes, view: MomentView) -> None:
    match = view.match
    window = slice(view.start_index, view.end_index + 1)
    for same_team, colour in ((True, DEFENDING_COLOUR), (False, ATTACKING_COLOUR)):
        columns = team_columns(match, view.losing_team_id, same_team)
        raw_path_x = match.player_x[window][:, columns]
        raw_path_y = match.player_y[window][:, columns]
        path_x, path_y = view.attack_direction.display(raw_path_x, raw_path_y)
        axis.plot(path_x, path_y, color=colour, linewidth=0.8, alpha=0.45)
        axis.scatter(path_x[0], path_y[0], s=40, color=colour, edgecolor="white", zorder=3)
    ball_x, ball_y = view.attack_direction.display(match.ball_x[window], match.ball_y[window])
    axis.plot(ball_x, ball_y, color=BALL_COLOUR, linestyle="--", linewidth=1.2)
    axis.scatter(ball_x[:1], ball_y[:1], s=30, color=BALL_COLOUR, zorder=4)


def guessed_defender_columns(view: MomentView) -> list[int]:
    column_of = {int(player_id): column for column, player_id in enumerate(view.match.player_ids)}
    guessed_ids = view.records.loc[~seen_at_both(view.records), "player_id"]
    return [column_of[int(player_id)] for player_id in guessed_ids]


def draw_guessed_defenders(axis: plt.Axes, view: MomentView) -> None:
    window = slice(view.start_index, view.end_index + 1)
    columns = guessed_defender_columns(view)
    raw_path_x = view.match.player_x[window][:, columns]
    raw_path_y = view.match.player_y[window][:, columns]
    path_x, path_y = view.attack_direction.display(raw_path_x, raw_path_y)
    axis.plot(path_x, path_y, color=GUESSED_COLOUR, linewidth=0.8, zorder=2)
    axis.scatter(path_x[0], path_y[0], s=40, color=GUESSED_COLOUR, edgecolor="white", zorder=3.5)


def time_text(seconds: float) -> str:
    return "never" if np.isnan(seconds) else f"{seconds:.1f} s"


def defender_line(number: int, record: pd.Series, seen: bool, view: MomentView) -> str:
    player_id = int(record["player_id"])
    player_name = view.player_names.get(player_id, str(player_id))
    shown_name = player_name if seen else "guessed (off camera)"
    could_text = time_text(record["envelope_time"])
    did_text = time_text(record["actual_time"])
    return f"{number}  {shown_name}: could {could_text}, did {did_text}"


def ordered_records(view: MomentView) -> pd.DataFrame:
    return view.records.sort_values("envelope_time", na_position="last")


def label_defenders(axis: plt.Axes, view: MomentView) -> None:
    match = view.match
    column_of = {int(player_id): column for column, player_id in enumerate(match.player_ids)}
    for number, (_, record) in enumerate(ordered_records(view).iterrows(), start=1):
        column = column_of[int(record["player_id"])]
        raw_start_x = match.player_x[view.start_index, column]
        raw_start_y = match.player_y[view.start_index, column]
        start_x, start_y = view.attack_direction.display(raw_start_x, raw_start_y)
        axis.annotate(str(number), (start_x, start_y), xytext=(4, 4), textcoords="offset points", fontsize=9)


def list_defenders(axis: plt.Axes, view: MomentView) -> None:
    records = ordered_records(view)
    seen = seen_at_both(records)
    lines = [
        defender_line(number, record, seen[label], view)
        for number, (label, record) in enumerate(records.iterrows(), start=1)
    ]
    listing = "\n".join(lines)
    axis.axis("off")
    axis.text(0.0, 0.5, listing, transform=axis.transAxes, ha="left", va="center", fontsize=8.5)


def mark_danger(axis: plt.Axes, danger_seconds: float, danger_label: str) -> None:
    axis.axvline(danger_seconds, color=BALL_COLOUR, linestyle=":", linewidth=1)
    axis.annotate(danger_label, (danger_seconds, 0.2), xytext=(3, 0), textcoords="offset points", fontsize=8)


def draw_clock(axis: plt.Axes, view: MomentView) -> None:
    frame_count = view.end_index - view.start_index + 1
    elapsed_seconds = np.arange(frame_count) / view.match.frame_rate
    possible_counts = could_be_back_counts(view.records, elapsed_seconds)
    actual_counts = was_back_counts(view.records, elapsed_seconds)
    axis.step(
        elapsed_seconds, possible_counts, where="post", color=POSSIBLE_COLOUR, linewidth=2, label="could be"
    )
    axis.step(
        elapsed_seconds, actual_counts, where="post", color=ACTUAL_COLOUR, linewidth=2, label="actually"
    )
    axis.fill_between(
        elapsed_seconds, actual_counts, possible_counts, step="post", color=POSSIBLE_COLOUR, alpha=0.2
    )
    axis.set_xlabel("seconds after the ball was lost")
    axis.set_ylabel("upfield defenders back goal-side of the ball")
    axis.set_ylim(0, len(view.records) + 0.5)
    axis.legend(frameon=False, loc="upper left")
    axis.spines[["top", "right"]].set_visible(False)
    mark_danger(axis, view.danger_seconds, view.danger_label)


def render_moment(view: MomentView, half_length: float, half_width: float) -> plt.Figure:
    figure, (pitch_axis, clock_axis, listing_axis) = plt.subplots(
        1, 3, figsize=(16, 5), gridspec_kw={"width_ratios": [1.7, 1, 0.75]}
    )
    draw_pitch(pitch_axis, half_length, half_width)
    draw_players(pitch_axis, view)
    draw_guessed_defenders(pitch_axis, view)
    label_defenders(pitch_axis, view)
    draw_clock(clock_axis, view)
    list_defenders(listing_axis, view)
    figure.suptitle(view.title, fontsize=11)
    figure.tight_layout()
    return figure
