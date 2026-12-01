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


def label_axis(axis: plt.Axes, match_count: int, recovery_count: int) -> None:
    axis.set_xlabel("Wrong: recoveries where a player beat the method's time (%)", color=TEXT_COLOUR)
    y_label = "Loose: mean seconds between the method's time\nand the actual recovery"
    axis.set_ylabel(y_label, color=TEXT_COLOUR)
    axis.set_title(
        f"How often each method is wrong, and how loose it is\n"
        f"{match_count} matches, {recovery_count} recoveries, match-bootstrap 95% intervals",
        fontsize=11,
        color=TEXT_COLOUR,
    )


def note_better_corner(axis: plt.Axes) -> None:
    axis.annotate(
        "better: rarely wrong and tight",
        (0.02, 0.1),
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


def style_axis(axis: plt.Axes, match_count: int, recovery_count: int) -> None:
    label_axis(axis, match_count, recovery_count)
    note_better_corner(axis)
    limit_axis_and_grid(axis)
    style_spines_and_ticks(axis)


def violation_percent(summary: dict) -> float:
    return summary["violation_rate"]["mean"] * 100


def render_proof(evidence: dict) -> plt.Figure:
    figure, axis = plt.subplots(figsize=(9, 5.5))
    draw_target(axis)
    styles = method_styles(evidence["settings"])
    for method_name, style in styles.items():
        draw_method(axis, evidence["methods"][method_name], style)
    style_axis(axis, evidence["matches"], evidence["achieved_recoveries"])
    for method_name, style in styles.items():
        label_method(axis, evidence["methods"][method_name], style)
    figure.tight_layout()
    return figure


def main() -> None:
    parser = argparse.ArgumentParser(prog="recovery-clock-proof-figure")
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    arguments = parser.parse_args()
    matplotlib.use("Agg")
    evidence = json.loads(arguments.results.read_text())
    figure = render_proof(evidence)
    figure.savefig(arguments.out, dpi=150)
