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
    idle_ms = sum(row["idle_ms"] for row in machines)
    gross_hours = exposure_ms / HOUR_MS
    combined_hours = sum(row["operational_ms"] for row in machines) / HOUR_MS
    rank = [r for r in tables["alarm_pareto"] if r["equipment_id"] == "fleet"]
    throughput = [r for r in tables["throughput"] if r["preceding_state"] == "all_states"]
    lines = [
        "# Stage 03 · Exploratory data analysis",
        "",
        f"The analysis uses the machine timeline derived from raw_data.csv before **{cutoff_date} at 00:00 SGT**.",
        "",
        "## Operating time by state",
        "",
        f"The fleet has **{gross_hours:,.2f} machine-hours**, including **{idle_ms / HOUR_MS:,.2f} idle hours** "
        f"({shown_pct(percent(idle_ms, exposure_ms))}). "
        f"Recorded unscheduled downtime and performance loss add up to **{combined_hours:,.2f} hours**.",
        "",
        "| Machine | Total hours | Production hours | Idle hours | Idle share | Scheduled hours | Unscheduled hours | Performance loss hours | Combined hours |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in machines:
        lines.append(table_line((
            row["equipment_id"], f'{row["exposure_ms"] / HOUR_MS:,.2f}',
            f'{row["production_ms"] / HOUR_MS:,.2f}', f'{row["idle_ms"] / HOUR_MS:,.2f}',
            shown_pct(percent(row["idle_ms"], row["exposure_ms"])), f'{row["scheduled_ms"] / HOUR_MS:,.2f}',
            f'{row["unscheduled_ms"] / HOUR_MS:,.2f}', f'{row["performance_loss_ms"] / HOUR_MS:,.2f}',
            f'{row["operational_ms"] / HOUR_MS:,.2f}',
        )))
    lines += [
        "",
        "State shares divide the duration in each state by total machine time. Alarm and counter calculations use available readings. "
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
        "An episode combines touching intervals with the same recorded active alarm code. An alarm activation requires "
        "a recorded value on both sides of the change. The transition analysis counts changes between touching states, including idle.",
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
        "| Origin | Horizon | Candidates | Unknown at issue | Crosses cutoff | Unknown future | Fully covered | Downtime-only positives | Combined positives |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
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
        candidates = counts["candidates"]
        issue_loss = shown_pct(percent(counts["unknown_at_issue"], candidates))
        cutoff_loss = shown_pct(percent(counts["crosses_cutoff"], candidates))
        lines.append(table_line((
            row["cadence"], f'{row["horizon_minutes"]} min', f"{candidates:,}",
            f'{counts["unknown_at_issue"]:,} ({issue_loss})',
            f'{counts["crosses_cutoff"]:,} ({cutoff_loss})',
            f'{counts["unknown_future"]:,} ({shown_pct(counts["future_loss_pct_of_eligible"])})',
            f'{row["covered"]:,}',
            f'{row["downtime_only_positive"]:,} ({shown_pct(row["downtime_only_positive_pct"])})',
            f'{row["combined_positive"]:,} ({shown_pct(row["combined_positive_pct"])})',
        )))
    lines += [
        "",
        "Eligible windows start within the machine timeline and end by the analysis cutoff. Idle contributes zero "
        "disruption time under both definitions. A complete window requires an exact duration match in normalized "
        "milliseconds, checked independently for each horizon. The issue and cutoff percentages use all candidates. "
        "Unknown future uses eligible windows. Both target definitions use the same fully covered windows.",
        "",
        "The scheduled grid runs every 15 minutes. The event cohort uses state changes and changes between recorded alarm values. The "
        "hybrid cohort deduplicates their union. Nearby origins share future time, so a large count can include the same disruption repeatedly.",
        "",
        "## Read the charts",
        "",
        "| Chart | Industrial interpretation |",
        "|---|---|",
        "| [State mix](../charts/stage_03/state_mix.png) | Compare time in production, idle, and disruption states. |",
        "| [Alarm Pareto](../charts/stage_03/alarm_pareto.png) | Rank frequent anonymized stop codes for investigation. The curve shows their cumulative share of all recorded episodes. |",
        "| [Monthly disruption](../charts/stage_03/monthly_operational_downtime.png) | Compare disruption time as a share of machine time. |",
        "| [State changes](../charts/stage_03/state_transitions.png) | Follow which states succeed each other, including transitions into and out of idle. |",
        "| [Target sensitivity](../charts/stage_03/target_sensitivity.png) | See how many fully covered scheduled windows qualify as the duration threshold increases. |",
        "| [Daily patterns](../charts/stage_03/daily_patterns.png) | Inspect the distribution and linear relationships between daily indicators. Pair counts and machine-specific correlations are in the tables. |",
        "",
        "## Reproduce and interpret",
        "",
        "Run `.venv/bin/python -m src.eda.run_eda` from the project root. See the "
        "[learning lesson](../../learning/06_EDA_AND_STATISTICS.md) and [file register](../../OUTPUT_FILE_REGISTER.md). "
        "Use the aggregated window audit to review label balance before fitting a model.",
        "",
    ]
    return "\n".join(lines)
