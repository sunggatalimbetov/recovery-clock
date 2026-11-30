def interval_text(estimate: dict, digits: int = 3) -> str:
    mean_text = f"{estimate['mean']:.{digits}f}"
    interval = f"[{estimate['ci_low']:.{digits}f}, {estimate['ci_high']:.{digits}f}]"
    return f"{mean_text} {interval} (n={estimate['n']})"


def method_lines(methods: dict) -> list[str]:
    lines = ["| Bound | Violation rate [95% CI] | Mean slack s [95% CI] |", "|---|---|---|"]
    for method_name, method in methods.items():
        violation = interval_text(method["violation_rate"])
        slack = interval_text(method["mean_slack_seconds"], digits=2)
        lines.append(f"| {method_name} | {violation} | {slack} |")
    return lines


def seen_lines(seen_groups: dict) -> list[str]:
    lines = ["| Seen or guessed | n | Envelope violations | Constant-speed violations |", "|---|---|---|---|"]
    for group_name, group in seen_groups.items():
        envelope_rate = f"{group['envelope_violation_rate']:.3f}"
        rival_rate = f"{group['constant_speed_violation_rate']:.3f}"
        lines.append(f"| {group_name} | {group['n']} | {envelope_rate} | {rival_rate} |")
    return lines


def headline_lines(evidence: dict) -> list[str]:
    gain_constant = interval_text(evidence["paired_slack_gain_vs_constant_speed"], digits=2)
    gain_top_speed = interval_text(evidence["paired_slack_gain_vs_top_speed_bound"], digits=2)
    gain_reaction = interval_text(evidence["paired_slack_gain_vs_reaction_delay"], digits=2)
    dominance = evidence["dominance_property_on_data"]
    return [
        f"Matches: {evidence['matches']}. Defender-loss records: {evidence['defender_loss_records']}. "
        f"Achieved recoveries: {evidence['achieved_recoveries']}.",
        "",
        f"Paired slack gain vs constant-speed rival (s, match bootstrap): {gain_constant}",
        f"Paired slack gain vs top-speed bound (s, match bootstrap): {gain_top_speed}",
        f"Paired slack gain vs reaction delay plus top speed (s, match bootstrap): {gain_reaction}",
        f"Dominance property: {dominance['envelope_earlier_than_top_speed_bound']} breaches "
        f"in {dominance['records_compared']} records",
    ]


def debt_lines(evidence: dict) -> list[str]:
    debt = evidence["recovery_debt"]
    reliability = evidence["player_debt_split_half_reliability"]
    interval = f"[{reliability['ci_low']:.2f}, {reliability['ci_high']:.2f}]"
    reliability_text = f"r={reliability['r']:.2f} {interval} (n={reliability['n']})"
    return [
        f"Feasible recoveries: {debt['feasible_recoveries']}",
        f"Mean recovery debt (s): {interval_text(debt['mean_debt_seconds'], digits=2)}",
        f"Share never made in window: {interval_text(debt['share_feasible_never_recovered'])}",
        f"Player debt split-half reliability: {reliability_text}",
    ]


def team_clock_lines(evidence: dict) -> list[str]:
    clock = evidence["team_clock"]
    gap_text = interval_text(clock["mean_gap_seconds_when_reached"], digits=2)
    never_text = interval_text(clock["share_never_reached"])
    return [
        f"Losses where {clock['defender_count']} defenders could get back: {clock['losses_where_feasible']}",
        f"Order-statistic breaches (actual k-th before possible k-th): {clock['order_statistic_breaches']}",
        f"Mean extra seconds to get {clock['defender_count']} back, when they got back: {gap_text}",
        f"Share of those losses where {clock['defender_count']} never got back in the window: {never_text}",
        f"Defender records guessed at the loss or at the end: {clock['guessed_defender_records']} "
        f"of {clock['defender_records']}",
    ]


def evidence_markdown(evidence: dict) -> str:
    sections = [
        ["# Recovery clock evidence", ""],
        headline_lines(evidence),
        ["", "## Bound validity and tightness", ""],
        method_lines(evidence["methods"]),
        ["", "## Extrapolation split", ""],
        seen_lines(evidence["seen_split"]),
        ["", "## Recovery debt (descriptive)", ""],
        debt_lines(evidence),
        ["", "## Team recovery clock", ""],
        team_clock_lines(evidence),
    ]
    all_lines = [line for section in sections for line in section]
    return "\n".join(all_lines) + "\n"
