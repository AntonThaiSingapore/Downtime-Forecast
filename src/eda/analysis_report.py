"""Write the Stage 03 findings from measured rows rather than hard-coded results."""

from src.eda.window_audit import percent


HOUR_MS = 3_600_000


def shown_pct(value):
    return "—" if value is None else f"{value:.2f}%"


def table_line(values):
    return "| " + " | ".join(str(value) for value in values) + " |"


def render_report(tables, cutoff_date):
    machines = tables["machine_summary"]
    coverage = tables["target_coverage"]
    sensitivity = tables["target_sensitivity"]
    exposure_ms = sum(row["exposure_ms"] for row in machines)
    observed_ms = sum(row["observed_ms"] for row in machines)
    gross_hours = exposure_ms / HOUR_MS
    combined_hours = sum(row["operational_ms"] for row in machines) / HOUR_MS
    rank = [r for r in tables["alarm_pareto"] if r["equipment_id"] == "fleet"]
    throughput = [r for r in tables["throughput"] if r["preceding_state"] == "all_states"]
    lines = [
        "# Stage 03 · Exploratory data analysis",
        "",
        f"Scope: each machine's recorded timeline before **{cutoff_date} at 00:00 SGT**. The analysis uses the Stage 02 DuckDB file.",
        "",
        "## Operating time and observation coverage",
        "",
        f"The fleet has **{gross_hours:,.2f} machine-hours** of exposure within the analysis scope. "
        f"Recorded observations cover **{shown_pct(percent(observed_ms, exposure_ms))}** of that exposure. "
        f"Recorded unscheduled downtime and performance loss add up to **{combined_hours:,.2f} hours**.",
        "",
        "| Machine | Observed hours | Unknown hours | Observed coverage | Production share of observed time | Unscheduled hours | Performance loss hours | Combined hours |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in machines:
        lines.append(table_line((
            row["equipment_id"], f'{row["observed_ms"] / HOUR_MS:,.2f}',
            f'{(row["imputed_ms"] + row["uncovered_ms"]) / HOUR_MS:,.2f}',
            shown_pct(row["observed_pct"]), shown_pct(row["production_pct_observed"]),
            f'{row["unscheduled_ms"] / HOUR_MS:,.2f}', f'{row["performance_loss_ms"] / HOUR_MS:,.2f}',
            f'{row["operational_ms"] / HOUR_MS:,.2f}',
        )))
    lines += [
        "",
        "Production share uses observed time as the denominator. Unknown exposure includes filled idle and uncovered spans. "
        "Performance loss can include continuing production, so combined hours measure time in an operational disruption state.",
        "",
        "## Alarms and transitions",
        "",
        "| Fleet alarm code | Observed episodes | Extra episodes on the same machine | Duration hours | Cumulative episode share |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in rank[:5]:
        lines.append(table_line((
            row["alarm_code"], f'{row["episodes"]:,}', f'{row["repeat_episodes"]:,}',
            f'{row["duration_ms"] / HOUR_MS:,.2f}', shown_pct(row["cumulative_episode_pct"]),
        )))
    lines += [
        "",
        "An episode combines touching observed spans with the same active alarm code. Episodes starting at a coverage gap "
        "retain a separate observed-activation flag. The transition analysis counts changes between touching observed states.",
        "",
        "## Counter quality and measured throughput",
        "",
        "| Machine | Valid pairs | Measured pair hours | Cartons from valid pairs | Cartons per measured hour |",
        "|---|---:|---:|---:|---:|",
    ]
    for row in throughput:
        lines.append(table_line((
            row["equipment_id"], f'{row["valid_pairs"]:,}', f'{row["measured_ms"] / HOUR_MS:,.2f}',
            f'{row["measured_output"]:,}', f'{row["cartons_per_measured_hour"]:,.1f}',
        )))
    lines += [
        "",
        "The pair starts and ends bracket the counter change. The state breakdown uses the preceding row as a traceable "
        "context for that bracket. The exact sampling phase of the counters is unknown. The throughput denominator is the "
        "sum of valid pair spans. Daily rates use pairs within one calendar day. Reset and missing pairs remain visible in the counter-quality table.",
        "",
        "## Target comparison at 10 minutes",
        "",
        "| Origin | Horizon | Eligible | Fully covered | Unknown future | Downtime-only positives | Combined positives |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    sampled = {
        (r["cadence"], r["horizon_minutes"]): r
        for r in coverage if r["equipment_id"] == "fleet" and r["issue_state"] == "all"
    }
    fleet_points = [
        r for r in sensitivity if r["equipment_id"] == "fleet" and r["threshold_minutes"] == 10
    ]
    for row in fleet_points:
        counts = sampled[row["cadence"], row["horizon_minutes"]]
        lines.append(table_line((
            row["cadence"], f'{row["horizon_minutes"]} min', f'{counts["eligible"]:,}', f'{row["covered"]:,}',
            f'{counts["unknown_future"]:,} ({shown_pct(counts["future_loss_pct_of_eligible"])})',
            f'{row["downtime_only_positive"]:,} ({shown_pct(row["downtime_only_positive_pct"])})',
            f'{row["combined_positive"]:,} ({shown_pct(row["combined_positive_pct"])})',
        )))
    lines += [
        "",
        "Eligible windows start in observed time and end by the analysis cutoff. The 60- and 120-minute coverage "
        "tests are independent. Both target definitions use the same fully covered windows at each horizon. "
        "The scheduled grid runs every 15 minutes. The event cohort uses observed state or alarm changes, and the "
        "hybrid cohort deduplicates their union. Nearby origins share future time, so a large count can include the same disruption repeatedly.",
        "",
        "## Read the charts",
        "",
        "| Chart | Industrial interpretation |",
        "|---|---|",
        "| [State mix](../charts/stage_03/state_mix.png) | See which time is observed, unknown, running, or disrupted before comparing the machines' production shares. |",
        "| [Alarm Pareto](../charts/stage_03/alarm_pareto.png) | Rank frequent anonymized stop codes for investigation. The curve shows their cumulative share of all recorded episodes. |",
        "| [Monthly disruption](../charts/stage_03/monthly_operational_downtime.png) | Compare disruption time over the recorded portion of each month. Review observed hours before interpreting a large swing. |",
        "| [State changes](../charts/stage_03/state_transitions.png) | Follow which recorded states succeed each other. The chart includes observed changes, so persistence has its own duration measure. |",
        "| [Target sensitivity](../charts/stage_03/target_sensitivity.png) | See how many fully observed scheduled windows qualify as the duration threshold increases. |",
        "| [Daily patterns](../charts/stage_03/daily_patterns.png) | Inspect the distribution and linear relationships between daily indicators. Pair counts and machine-specific correlations are in the tables. |",
        "",
        "## Reproduce and interpret",
        "",
        "Run `.venv/bin/python -m src.eda.run_eda` from the project root. See the "
        "[learning lesson](../../learning/06_EDA_AND_STATISTICS.md) and [file register](../../OUTPUT_FILE_REGISTER.md). "
        "Use the aggregated window audit to review label balance, not to evaluate a fitted model.",
        "",
    ]
    return "\n".join(lines)
