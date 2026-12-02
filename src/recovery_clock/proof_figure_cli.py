import argparse
import json
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt

TEXT_COLOUR = "#1f1f1f"
MUTED_TEXT_COLOUR = "#6b6b6b"
TARGET_LINE_COLOUR = "#9c9c9c"
TARGET_VIOLATION_PERCENT = 1.0


def method_styles(settings: dict) -> dict[str, dict]:
    return {
        "envelope": {
            "label": "Recovery clock envelope",
            "colour": "#257de0",
            "marker": "o",
        },
        "constant_speed": {
            "label": f"Constant speed ({settings['rival_constant_speed']:g} m/s)",
            "colour": "#f47230",
            "marker": "s",
        },
        "time_to_intercept": {
            "label": f"Time to intercept (reaction {settings['rival_reaction_time']:g} s)",
            "colour": "#00b894",
            "marker": "^",
        },
        "top_speed": {
            "label": "Top speed only",
            "colour": "#f2a600",
            "marker": "D",
        },
    }


def runreach_method_styles() -> dict[str, dict]:
    return {
        "ours": {
            "label": "Reachable lens (ours)",
            "colour": "#257de0",
            "marker": "o",
            "soundness_key": "ours_pair_soundness",
            "offset": (10, 6),
        },
        "drift_disc": {
            "label": "Momentum drift disc",
            "colour": "#f47230",
            "marker": "s",
            "soundness_key": "drift_disc_pair_soundness",
            "offset": (10, -14),
        },
        "speed_disc": {
            "label": "Speed-only disc",
            "colour": "#f2a600",
            "marker": "D",
            "soundness_key": "speed_disc_pair_soundness",
            "offset": (10, 4),
        },
        "unravel": {
            "label": "2D time to intercept",
            "colour": "#00b894",
            "marker": "^",
            "soundness_key": "unravel_pair_soundness",
            "offset": (-10, 6),
        },
    }


def interval_arms(summary: dict, scale: float) -> tuple[list[float], list[float]]:
    lower_arm = (summary["mean"] - summary["ci_low"]) * scale
    upper_arm = (summary["ci_high"] - summary["mean"]) * scale
    return [lower_arm], [upper_arm]


def draw_method(axis: plt.Axes, summary: dict, style: dict) -> None:
    violation = summary["violation_rate"]
    slack = summary["mean_slack_seconds"]
    x_value = violation_percent(summary)
    y_value = slack["mean"]
    axis.errorbar(
        x_value,
        y_value,
        xerr=interval_arms(violation, 100),
        yerr=interval_arms(slack, 1),
        fmt=style["marker"],
        color=style["colour"],
        markersize=9,
        markeredgecolor="white",
        markeredgewidth=2,
        elinewidth=2,
        capsize=0,
        zorder=3,
    )


def label_method(axis: plt.Axes, summary: dict, style: dict) -> None:
    x_value = violation_percent(summary)
    y_value = summary["mean_slack_seconds"]["mean"]
    axis_left, axis_right = axis.get_xlim()
    label_on_left = x_value > (axis_left + axis_right) / 2
    axis.annotate(
        style["label"],
        (x_value, y_value),
        xytext=(-10, 6) if label_on_left else (10, 6),
        textcoords="offset points",
        horizontalalignment="right" if label_on_left else "left",
        fontsize=10,
        color=TEXT_COLOUR,
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5},
        zorder=4,
    )


def draw_target(axis: plt.Axes) -> None:
    axis.axvline(TARGET_VIOLATION_PERCENT, color=TARGET_LINE_COLOUR, linestyle="--", linewidth=1, zorder=1)
    axis.annotate(
        "1% target",
        (TARGET_VIOLATION_PERCENT, 0),
        xycoords=("data", "axes fraction"),
        xytext=(4, 6),
        textcoords="offset points",
        fontsize=9,
        color=MUTED_TEXT_COLOUR,
    )


def label_axis(axis: plt.Axes, match_count: int, recovery_count: int, title_prefix: str = "") -> None:
    axis.set_xlabel("Wrong: recoveries where a player beat the method's time (%)", color=TEXT_COLOUR)
    y_label = "Loose: mean seconds between the method's time\nand the actual recovery"
    axis.set_ylabel(y_label, color=TEXT_COLOUR)
    heading = (
        f"{title_prefix}Transition recovery"
        if title_prefix
        else "How often each method is wrong, and how loose it is"
    )
    axis.set_title(
        f"{heading}\n{match_count} matches, {recovery_count} recoveries, match-bootstrap 95% intervals",
        fontsize=11,
        color=TEXT_COLOUR,
    )


def note_better_corner(
    axis: plt.Axes, text: str = "better: rarely wrong and tight", y_fraction: float = 0.1
) -> None:
    axis.annotate(
        text,
        (0.02, y_fraction),
        xycoords="axes fraction",
        fontsize=9,
        color=MUTED_TEXT_COLOUR,
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5},
        zorder=4,
    )


def limit_axis_and_grid(axis: plt.Axes) -> None:
    axis.set_xlim(left=-0.2)
    axis.set_ylim(bottom=0)
    axis.grid(color="#ececec", linewidth=0.8)
    axis.set_axisbelow(True)


def style_spines_and_ticks(axis: plt.Axes) -> None:
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        axis.spines[side].set_color("#c4c4c4")
    axis.tick_params(colors=MUTED_TEXT_COLOUR)


def style_axis(axis: plt.Axes, match_count: int, recovery_count: int, title_prefix: str = "") -> None:
    label_axis(axis, match_count, recovery_count, title_prefix)
    note_better_corner(axis)
    limit_axis_and_grid(axis)
    style_spines_and_ticks(axis)


def violation_percent(summary: dict) -> float:
    return summary["violation_rate"]["mean"] * 100


def draw_transition_panel(axis: plt.Axes, evidence: dict, title_prefix: str = "") -> None:
    draw_target(axis)
    styles = method_styles(evidence["settings"])
    for method_name, style in styles.items():
        draw_method(axis, evidence["methods"][method_name], style)
    style_axis(axis, evidence["matches"], evidence["achieved_recoveries"], title_prefix)
    for method_name, style in styles.items():
        label_method(axis, evidence["methods"][method_name], style)


def draw_runreach_method(axis: plt.Axes, soundness: dict, unreachable: dict, style: dict) -> None:
    x_value = (1.0 - soundness[style["soundness_key"]]) * 100.0
    y_value = unreachable["mean"] * 100.0
    y_error_arms = interval_arms(unreachable, 100.0)
    axis.errorbar(
        x_value,
        y_value,
        yerr=y_error_arms,
        fmt=style["marker"],
        color=style["colour"],
        markersize=9,
        markeredgecolor="white",
        markeredgewidth=2,
        elinewidth=2,
        capsize=0,
        zorder=3,
    )


def label_runreach_method(axis: plt.Axes, soundness: dict, unreachable: dict, style: dict) -> None:
    x_value = (1.0 - soundness[style["soundness_key"]]) * 100.0
    y_value = unreachable["mean"] * 100.0
    axis_left, axis_right = axis.get_xlim()
    label_on_left = x_value > (axis_left + axis_right) / 2
    axis.annotate(
        style["label"],
        (x_value, y_value),
        xytext=style["offset"],
        textcoords="offset points",
        horizontalalignment="right" if label_on_left else "left",
        fontsize=10,
        color=TEXT_COLOUR,
        bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5},
        zorder=4,
    )


def style_runreach_axis(axis: plt.Axes, match_count: int, pair_count: int, free_count: int) -> None:
    axis.set_xlabel("Wrong: defender-run pairs beating the method (%)", color=TEXT_COLOUR)
    axis.set_ylabel("Tight: free runs proven unreachable (%)", color=TEXT_COLOUR)
    axis.set_title(
        f"B. Off-ball run reachability\n"
        f"{match_count} matches, {pair_count:,} pairs, {free_count:,} free runs, 95% intervals",
        fontsize=11,
        color=TEXT_COLOUR,
    )
    note_better_corner(axis, "better: rarely wrong and high", y_fraction=0.88)
    limit_axis_and_grid(axis)
    axis.set_ylim(0, 48)
    style_spines_and_ticks(axis)


def draw_runreach_panel(axis: plt.Axes, runreach_evidence: dict) -> None:
    headline = runreach_evidence["headline"]
    soundness = headline["soundness"]
    unreachable = headline["unreachable_of_free"]
    styles = runreach_method_styles()
    draw_target(axis)
    for method_name, style in styles.items():
        draw_runreach_method(axis, soundness, unreachable[method_name], style)
    style_runreach_axis(
        axis, runreach_evidence["matches"], soundness["defender_pairs"], unreachable["free_runs"]
    )
    for method_name, style in styles.items():
        label_runreach_method(axis, soundness, unreachable[method_name], style)


def render_proof(evidence: dict) -> plt.Figure:
    figure, axis = plt.subplots(figsize=(9, 5.5))
    draw_transition_panel(axis, evidence)
    figure.tight_layout()
    return figure


def render_two_panel_proof(evidence: dict, runreach_evidence: dict) -> plt.Figure:
    figure, (left_axis, right_axis) = plt.subplots(1, 2, figsize=(15, 5.5))
    draw_transition_panel(left_axis, evidence, title_prefix="A. ")
    draw_runreach_panel(right_axis, runreach_evidence)
    figure.tight_layout()
    return figure


def main() -> None:
    parser = argparse.ArgumentParser(prog="recovery-clock-proof-figure")
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--runreach-results", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    matplotlib.use("Agg")
    results_text = arguments.results.read_text()
    evidence = json.loads(results_text)
    if arguments.runreach_results is not None:
        runreach_text = arguments.runreach_results.read_text()
        runreach_evidence = json.loads(runreach_text)
        figure = render_two_panel_proof(evidence, runreach_evidence)
    else:
        figure = render_proof(evidence)
    figure.savefig(arguments.out, dpi=150)
