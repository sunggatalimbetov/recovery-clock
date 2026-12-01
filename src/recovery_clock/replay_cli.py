import argparse
from dataclasses import dataclass
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.animation import FFMpegWriter, FuncAnimation, PillowWriter
from mplsoccer import Pitch

from recovery_clock.counter_moment import MOMENT_PICKERS, CounterMoment
from recovery_clock.kinematics import interpolate_gaps
from recovery_clock.match_model import RecoverySettings
from recovery_clock.record_measures import could_be_back_by, could_be_back_count, seen_at_both
from recovery_clock.skillcorner_adapter import discover_match_directories

DEFENDING_COLOUR = "#257de0"
ATTACKING_COLOUR = "#f47230"
GUESSED_COLOUR = "#b0b0b0"
BALL_COLOUR = "#1f1f1f"
TEXT_COLOUR = "#1f1f1f"
HOLD_SECONDS = 2.0
LEAD_IN_SECONDS = 2.0
LOSS_FLASH_SECONDS = 1.0
FADED_ALPHA = 0.3
KEY_TEXT = (
    "Blue: team that lost the ball (faded: already behind the ball at the loss, not counted). "
    "Orange: team that won it.\n"
    "Dashed line: 1 m goal-side of the ball. Ring: could have got past it by now. "
    "Filled: past it right now. Grey: off camera, not named."
)


@dataclass(frozen=True)
class ReplayScene:
    moment: CounterMoment
    upfield_seen: np.ndarray
    names: list[str]
    headline: str
    first_row: int
    ball_x: np.ndarray
    ball_y: np.ndarray
    goal_side_margin: float


def lead_in_first_row(moment: CounterMoment) -> int:
    lead_in_frames = round(LEAD_IN_SECONDS * moment.tracking.frame_rate)
    return max(moment.window[0] - lead_in_frames, 0)


def filled_ball_tracks(moment: CounterMoment, first_row: int) -> tuple[np.ndarray, np.ndarray]:
    rows = slice(first_row, moment.window[1] + 1)
    match = moment.tracking
    display_x, display_y = moment.attack_direction.display(match.ball_x[rows], match.ball_y[rows])
    filled_x = interpolate_gaps(display_x)
    filled_y = interpolate_gaps(display_y)
    return filled_x, filled_y


def build_scene(moment: CounterMoment, settings: RecoverySettings) -> ReplayScene:
    seen = seen_at_both(moment.records).to_numpy()
    names = [
        moment.player_names.get(int(player_id), str(player_id)) if is_seen else ""
        for player_id, is_seen in zip(moment.records["player_id"], seen, strict=True)
    ]
    headline = "\n".join(moment.title_lines)
    first_row = lead_in_first_row(moment)
    ball_x, ball_y = filled_ball_tracks(moment, first_row)
    return ReplayScene(
        moment=moment,
        upfield_seen=seen,
        names=names,
        headline=headline,
        first_row=first_row,
        ball_x=ball_x,
        ball_y=ball_y,
        goal_side_margin=settings.goal_side_margin,
    )


def frame_positions(scene: ReplayScene, row: int) -> tuple[np.ndarray, np.ndarray]:
    match = scene.moment.tracking
    return scene.moment.attack_direction.display(match.player_x[row], match.player_y[row])


def team_masks(scene: ReplayScene) -> tuple[np.ndarray, np.ndarray]:
    match = scene.moment.tracking
    is_losing_team = match.player_team_ids == scene.moment.loss.losing_team_id
    return is_losing_team, ~is_losing_team


def back_now_mask(
    scene: ReplayScene, player_x: np.ndarray, ball_x: float, elapsed_seconds: float
) -> np.ndarray:
    goal_side_line = ball_x - scene.goal_side_margin
    upfield_x = player_x[scene.moment.defender_columns]
    return (elapsed_seconds >= 0) & (upfield_x <= goal_side_line)


def status_text(scene: ReplayScene, elapsed_seconds: float, back_now: np.ndarray) -> str:
    if elapsed_seconds < 0:
        return f"{-elapsed_seconds:3.1f} s before the loss: they still have the ball"
    if elapsed_seconds < LOSS_FLASH_SECONDS:
        return "BALL LOST"
    moment = scene.moment
    could_count = could_be_back_count(moment.records, elapsed_seconds)
    back_now_count = int(back_now.sum())
    is_past_danger = bool(moment.danger_kind) and elapsed_seconds >= moment.danger_seconds
    danger_note = f"   {moment.danger_kind}" if is_past_danger else ""
    return (
        f"{elapsed_seconds:4.1f} s after the loss   could be back: {could_count}   "
        f"back now: {back_now_count}{danger_note}"
    )


def draw_other_players(
    axis: plt.Axes, scene: ReplayScene, player_x: np.ndarray, player_y: np.ndarray
) -> None:
    defending, attacking = team_masks(scene)
    defending[scene.moment.defender_columns] = False
    axis.scatter(player_x[attacking], player_y[attacking], s=70, color=ATTACKING_COLOUR, zorder=3)
    axis.scatter(
        player_x[defending], player_y[defending], s=70, color=DEFENDING_COLOUR, alpha=FADED_ALPHA, zorder=3
    )


def draw_goal_side_line(axis: plt.Axes, ball_x: float, margin: float) -> None:
    if np.isnan(ball_x):
        return
    line_x = ball_x - margin
    axis.axvline(line_x, color=BALL_COLOUR, linestyle="--", linewidth=1, alpha=0.6, zorder=2)


def draw_frame(axis: plt.Axes, pitch: Pitch, scene: ReplayScene, row: int) -> None:
    moment = scene.moment
    elapsed_seconds = (row - moment.window[0]) / moment.tracking.frame_rate
    ball_x = float(scene.ball_x[row - scene.first_row])
    ball_y = float(scene.ball_y[row - scene.first_row])
    axis.clear()
    pitch.draw(ax=axis)
    player_x, player_y = frame_positions(scene, row)
    back_now = back_now_mask(scene, player_x, ball_x, elapsed_seconds)
    draw_other_players(axis, scene, player_x, player_y)
    draw_upfield_defenders(axis, scene, (player_x, player_y), elapsed_seconds, back_now)
    if elapsed_seconds >= 0:
        draw_goal_side_line(axis, ball_x, scene.goal_side_margin)
    axis.scatter([ball_x], [ball_y], s=30, color=BALL_COLOUR, zorder=5)
    title = status_text(scene, elapsed_seconds, back_now)
    axis.set_title(title, fontsize=11, color=TEXT_COLOUR)


def draw_upfield_defenders(
    axis: plt.Axes,
    scene: ReplayScene,
    positions: tuple[np.ndarray, np.ndarray],
    elapsed_seconds: float,
    back_now: np.ndarray,
) -> None:
    player_x, player_y = positions
    could_be_back = could_be_back_by(scene.moment.records, elapsed_seconds).to_numpy()
    for index, column in enumerate(scene.moment.defender_columns):
        colour = DEFENDING_COLOUR if scene.upfield_seen[index] else GUESSED_COLOUR
        x_value, y_value = player_x[column], player_y[column]
        axis.scatter([x_value], [y_value], s=70, color=colour, zorder=4)
        if could_be_back[index]:
            axis.scatter(
                [x_value], [y_value], s=260, facecolors="none", edgecolors=colour, linewidths=2, zorder=4
            )
        if back_now[index]:
            axis.scatter([x_value], [y_value], s=260, color=colour, alpha=0.35, zorder=3)
        if scene.names[index]:
            axis.annotate(
                scene.names[index], (x_value, y_value), xytext=(6, 6), textcoords="offset points", fontsize=8
            )


def animation_writer(out_path: Path, frames_per_second: int) -> FFMpegWriter | PillowWriter:
    if out_path.suffix == ".gif":
        return PillowWriter(fps=frames_per_second)
    return FFMpegWriter(fps=frames_per_second, bitrate=3000)


def render_replay(scene: ReplayScene, out_path: Path) -> None:
    moment = scene.moment
    match = moment.tracking
    half_length, half_width = moment.pitch_half_dimensions
    last_row = moment.window[1]
    hold_frames = int(HOLD_SECONDS * match.frame_rate)
    rows = list(range(scene.first_row, last_row + 1)) + [last_row] * hold_frames
    pitch = Pitch(pitch_type="skillcorner", pitch_length=2 * half_length, pitch_width=2 * half_width)
    figure, axis = plt.subplots(figsize=(10, 7))
    figure.suptitle(scene.headline, fontsize=11, color=TEXT_COLOUR)
    figure.text(0.5, 0.03, KEY_TEXT, ha="center", fontsize=8, color=TEXT_COLOUR)
    animation = FuncAnimation(figure, lambda row: draw_frame(axis, pitch, scene, row), frames=rows)
    frame_rate = round(match.frame_rate)
    writer = animation_writer(out_path, frame_rate)
    animation.save(str(out_path), writer=writer)


def chosen_match_directories(data_directories: list[Path], match_id: str | None) -> list[Path]:
    match_directories = [path for folder in data_directories for path in discover_match_directories(folder)]
    if match_id:
        return [path for path in match_directories if path.name == match_id]
    return match_directories


def parse_arguments() -> argparse.Namespace:
    states = sorted(MOMENT_PICKERS)
    parser = argparse.ArgumentParser(prog="recovery-clock-replay")
    parser.add_argument("--data-dir", type=Path, nargs="+", required=True)
    parser.add_argument("--match-id", type=str)
    parser.add_argument("--state", choices=states, default="time-given-away")
    parser.add_argument("--out", type=Path, required=True, help="a .gif, or a .mp4 (needs ffmpeg installed)")
    return parser.parse_args()


def main() -> None:
    arguments = parse_arguments()
    matplotlib.use("Agg")
    settings = RecoverySettings()
    match_directories = chosen_match_directories(arguments.data_dir, arguments.match_id)
    picker = MOMENT_PICKERS[arguments.state]
    moment = picker(match_directories, settings)
    scene = build_scene(moment, settings)
    render_replay(scene, arguments.out)
    print(f"Wrote {arguments.out}")
