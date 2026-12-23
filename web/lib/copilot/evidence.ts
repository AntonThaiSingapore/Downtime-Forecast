import {
  algorithmName, alarmsLabel, contributions, formatCount, formatEvidenceClock, formatPercent, formatPoints,
  scopeName, stateName, stateNames, triggerName,
} from "../format.ts"
import type { ReplayArchive, ReplayMachine, ReplayManifest } from "../replay-types.ts"
import { forecastAtOrBefore, observedAlarms, overlapMs, replayFrame } from "../replay-view.ts"
import type { Event, MachineState, Validation } from "../types.ts"
import type { CopilotQuestion, Evidence, FindingKind, ToolName, ToolResult } from "./types.ts"

const MINUTE_MS = 60_000
const RECENT_EVENTS = 6
const seconds = (valueMs: number) => `${(valueMs / 1000).toFixed(3)} s`

export function copilotContext(
  archive: ReplayArchive, manifest: ReplayManifest, query: CopilotQuestion, policies: Validation["policies"],
) {
  const source = archive.machines.find(row => row.equipment_id === query.equipment_id)
  if (!source) throw new Error("Machine missing from the replay archive")
  const frame = replayFrame(archive, manifest, query.at_ms, query.lookback_minutes)
  const machine = frame.machines[archive.machines.indexOf(source)]
  const requestedFrom = query.at_ms - query.lookback_minutes * MINUTE_MS
  const from = Math.max(manifest.start_ms, requestedFrom)
  const clock = { ...frame.clock, since_ms: from }
  const events = machine.events.filter(row => row.observed_end_ms > from || row.start_ms === query.at_ms)
  const stamp = (at: number) => `${formatEvidenceClock(at, clock, true)} SGT`
  const forecast = machine.forecasts[query.horizon_minutes]
  const prior = forecast ? forecastAtOrBefore(source, forecast.origin_ms - 1, query.horizon_minutes, manifest) : undefined
  return { query, frame, clock, machine, source, events, requestedFrom, from, stamp, forecast, prior, policies }
}

type Context = ReturnType<typeof copilotContext>
type Statement = [FindingKind, string]
type EvidenceTable = Pick<Evidence, "source" | "detail" | "columns" | "rows" | "href">

function report(name: ToolName, table: EvidenceTable, ...statements: Statement[]): ToolResult {
  return {
    evidence: { id: name, ...table },
    findings: statements.map(([kind, text], index) => ({ id: `${name}.${index + 1}`, kind, text, evidence_id: name })),
  }
}

function machineStatus(ctx: Context) {
  const state = ctx.machine.state
  const event = ctx.events.find(row => !row.closed)
  return report("machine_status", {
    source: "Machine state intervals", detail: `State at ${ctx.stamp(ctx.clock.at_ms)}`,
    href: `/investigation/${ctx.query.equipment_id}`, columns: ["Field", "Recorded value"],
    rows: state ? [["State", stateName(state.state)], ["State began", ctx.stamp(state.state_start_ms)],
      ["Elapsed state time", seconds(ctx.clock.at_ms - state.state_start_ms)],
      ["Alarm", alarmsLabel(state.logged_alarm)], ["Active interval CSV line", formatCount(event?.csv_line)]] : [],
  }, state ? ["Observation", `${ctx.query.equipment_id} is in ${stateName(state.state).toLowerCase()} with alarm ${alarmsLabel(state.logged_alarm)}.`]
    : ["Unknown", `The archive has no active machine state for ${ctx.query.equipment_id} at this time.`])
}

function fleetComparison(ctx: Context) {
  const horizon = ctx.query.horizon_minutes
  const ranked = ctx.frame.machines.map(machine => ({ machine, forecast: machine.forecasts[horizon] }))
    .sort((a, b) => (b.forecast?.probability ?? -1) - (a.forecast?.probability ?? -1))
  const available = ranked.filter(row => row.forecast)
  const top = available[0]
  const flagged = available.filter(row => row.forecast?.alert)
  const rank = available.findIndex(row => row.machine.equipment_id === ctx.query.equipment_id) + 1
  const findings: Statement[] = []
  if (top?.forecast) {
    findings.push(["ML prediction", `${top.machine.equipment_id} has the highest available ${horizon}-minute risk at ${formatPercent(top.forecast.probability, 2)}. ${flagged.length} of ${available.length} available forecasts meet their alert cutoff.${rank ? ` ${ctx.query.equipment_id} ranks ${rank} of ${available.length}.` : ""}`])
    if (flagged.length) findings.push(["Suggested investigation", `Review ${flagged[0].machine.equipment_id}'s recent state changes and alarm activations first among the flagged machines.`])
  } else findings.push(["Unknown", "No machine has an active forecast for this horizon at the selected time."])
  return report("fleet_comparison", {
    source: "Saved fleet forecasts and latest machine states", detail: `Sorted by ${horizon}-minute probability`, href: "/downtime-risk",
    columns: ["Machine", "State", "Probability", "Cutoff", "Alert", "Issue time"],
    rows: ranked.map(({ machine, forecast }) => [machine.equipment_id, stateName(machine.state?.state),
      formatPercent(forecast?.probability, 2), formatPercent(forecast?.threshold, 2),
      forecast ? forecast.alert ? "Elevated" : "Below cutoff" : "Unavailable", forecast ? ctx.stamp(forecast.origin_ms) : "Unavailable"]),
  }, ...findings)
}

function forecastRetrieval(ctx: Context) {
  const { forecast, prior } = ctx
  const findings: Statement[] = []
  if (forecast) {
    findings.push(["ML prediction", `${ctx.query.equipment_id}'s ${forecast.horizon_minutes}-minute probability is ${formatPercent(forecast.probability, 2)}. It ${forecast.alert ? "meets" : "is below"} its ${formatPercent(forecast.threshold, 2)} alert cutoff. The forecast was issued at ${ctx.stamp(forecast.origin_ms)}.`])
    if (prior) findings.push(["Calculated statistic", `Compared with the previous same-horizon forecast, risk changed from ${formatPercent(prior.probability, 2)} to ${formatPercent(forecast.probability, 2)} (${formatPoints(forecast.probability - prior.probability)}).`])
  } else findings.push(["Unknown", "An active forecast is unavailable for this machine, horizon and time."])
  return report("forecast_retrieval", {
    source: "Frozen forecast records", href: `/forecasts/${ctx.query.equipment_id}`,
    detail: "Probability of at least 600 seconds of combined unscheduled downtime and performance loss in the forecast window.",
    columns: ["Issue time", "Trigger", "Probability", "Cutoff", "Window ends"],
    rows: [forecast, prior].flatMap(row => row ? [[ctx.stamp(row.origin_ms), triggerName(row.trigger_type),
      formatPercent(row.probability, 2), formatPercent(row.threshold, 2), ctx.stamp(row.origin_ms + row.horizon_minutes * MINUTE_MS)]] : []),
  }, ...findings)
}

function history(ctx: Context) {
  const totals: Record<MachineState, number> = { production: 0, idle: 0, scheduled_downtime: 0, downtime: 0, performance_loss: 0 }
  for (const row of ctx.events) totals[row.state] += overlapMs(row.start_ms, row.observed_end_ms, ctx.from, ctx.clock.at_ms)
  const observed = Object.values(totals).reduce((sum, value) => sum + value, 0)
  const unknown = ctx.clock.at_ms - ctx.requestedFrom - observed
  const disruption = totals.downtime + totals.performance_loss
  const findings: Statement[] = []
  if (observed > 0) findings.push(["Calculated statistic", `In the requested ${ctx.query.lookback_minutes}-minute lookback, ${ctx.query.equipment_id} recorded ${seconds(totals.downtime)} of unscheduled downtime and ${seconds(totals.performance_loss)} of performance loss. Combined observed disruption was ${seconds(disruption)}.`])
  if (unknown > 0) findings.push(["Unknown", `${seconds(unknown)} of the requested lookback has no available state evidence. The totals describe observed time.`])
  return report("historical_analysis", {
    source: "Sum of clipped machine-state intervals", href: `/investigation/${ctx.query.equipment_id}`,
    detail: `Requested ${ctx.stamp(ctx.requestedFrom)} to ${ctx.stamp(ctx.clock.at_ms)}. The available intervals cover ${seconds(observed)}.`,
    columns: ["State", "Observed duration"],
    rows: [...(Object.keys(totals) as MachineState[]).map(state => [stateNames[state], observed > 0 ? seconds(totals[state]) : "Unavailable"]),
      ["Combined disruption", observed > 0 ? seconds(disruption) : "Unavailable"], ["Unobserved time", seconds(unknown)]],
  }, ...findings)
}

function alarms(ctx: Context) {
  const activations = observedAlarms(ctx.source, ctx.requestedFrom, ctx.clock.at_ms)
  const codes = new Map<string, { count: number; last: number }>()
  for (const { alarm_code, start_ms } of activations) {
    if (ctx.query.alarm_code && alarm_code !== ctx.query.alarm_code) continue
    codes.set(alarm_code, { count: (codes.get(alarm_code)?.count ?? 0) + 1, last: start_ms })
  }
  const ranked = Array.from(codes).sort(([a, x], [b, y]) => y.count - x.count || a.localeCompare(b))
  const first = ranked[0]
  const findings: Statement[] = [first
    ? ["Calculated statistic", `${first[0]} recorded ${first[1].count} activation${first[1].count === 1 ? "" : "s"} in the ${ctx.query.lookback_minutes}-minute lookback${ctx.query.alarm_code ? "" : ", the highest observed count"}. The latest was at ${ctx.stamp(first[1].last)}.`]
    : ["Observation", `The available alarm history contains no matching activations${ctx.query.alarm_code ? ` for ${ctx.query.alarm_code}` : ""} in this lookback.`]]
  if (first && first[1].count > 1) findings.push(["Hypothesis", `Recurring ${first[0]} activations may align with separate disruptions. Compare their timestamps with the state transitions to test that.`])
  if (ctx.requestedFrom < ctx.from) findings.push(["Unknown", "Alarm history before Day 1 is outside the available archive."])
  return report("alarm_investigation", {
    source: "Observed alarm activation records", href: `/investigation/${ctx.query.equipment_id}`,
    detail: "Each recorded activation counts once, at the time the alarm code becomes active.", columns: ["Code", "Activations", "Latest activation"],
    rows: ranked.map(([code, row]) => [code, formatCount(row.count), ctx.stamp(row.last)]),
  }, ...findings)
}

function events(ctx: Context) {
  const rows = ctx.events.slice(0, RECENT_EVENTS)
  const transitions = ctx.machine.transitions.filter(row => row.transition_ms > ctx.requestedFrom)
  const newest = transitions[0]
  const findings: Statement[] = []
  if (newest) findings.push(["Observation", `The latest recorded transition was from ${stateName(newest.previous_state).toLowerCase()} to ${stateName(newest.new_state).toLowerCase()} at ${ctx.stamp(newest.transition_ms)}${newest.csv_line ? `, CSV line ${formatCount(newest.csv_line)}` : ""}.`])
  const latest = rows[0]
  if (newest && latest?.start_ms === newest.transition_ms && latest.logged_alarm && latest.logged_alarm !== "A_000"
    && (latest.state === "downtime" || latest.state === "performance_loss")) {
    findings.push(["Hypothesis", `The logged ${latest.logged_alarm} alarm and the disruption may belong to the same incident.`])
  }
  if (rows.length) findings.push(["Suggested investigation", "Compare the latest state change and adjacent CSV lines with the operator's record. Check whether the alarm activation and state change coincide."])
  else findings.push(["Unknown", "No machine intervals are visible in this lookback."])
  return report("event_investigation", {
    source: "Timestamped machine intervals and state transitions", href: `/investigation/${ctx.query.equipment_id}`,
    detail: `${transitions.length} recorded state transitions. Showing ${rows.length} of ${ctx.events.length} intervals, newest first.`,
    columns: ["CSV line", "Start", "Observed through", "State", "Alarm", "Record"],
    rows: rows.map(row => [formatCount(row.csv_line), ctx.stamp(row.start_ms), ctx.stamp(row.observed_end_ms),
      stateName(row.state), alarmsLabel(row.logged_alarm), row.closed ? "Closed" : "Open"]),
  }, ...findings)
}

function shap(ctx: Context) {
  const { forecast, prior } = ctx
  const rows = forecast ? contributions(forecast, ctx.query.equipment_id) : []
  const compared = rows.map(row => ({ ...row, difference: prior ? row.change - (prior[`shap_${row.key}`] ?? 0) : null }))
  const strongest = compared[0]
  const movedMost = compared.toSorted((a, b) => Math.abs(b.difference ?? 0) - Math.abs(a.difference ?? 0))[0]
  const findings: Statement[] = []
  if (forecast && strongest) {
    findings.push(["Model explanation", `${strongest.label} had the largest absolute contribution (${formatPoints(strongest.change)}) to the forecast of ${formatPercent(forecast.probability, 2)}, from a ${formatPercent(forecast.reference_probability, 2)} training reference.`])
    if (movedMost?.difference) findings.push(["Model explanation", `${movedMost.label} had the largest contribution change versus the previous issue (${formatPoints(movedMost.difference)}). These values describe the model's response to its inputs.`])
  } else findings.push(["Unknown", "No forecast explanation is available at this machine, horizon and time."])
  return report("shap_explanation", {
    source: "Frozen SHAP probability contributions", href: `/explainability/${ctx.query.equipment_id}`,
    detail: forecast ? `Inputs were recorded by ${ctx.stamp(forecast.origin_ms)}. SHAP entries add to the training reference to reconstruct the risk.` : "No active forecast to explain.",
    columns: ["Input", "At issue", "Contribution", "Change vs previous"],
    rows: forecast ? [["Training reference", formatPercent(forecast.reference_probability, 2), "Starting probability",
      prior ? formatPoints(forecast.reference_probability - prior.reference_probability) : "Unavailable"],
      ...compared.map(row => [row.label, row.measurement, formatPoints(row.change), row.difference == null ? "Unavailable" : formatPoints(row.difference)])] : [],
  }, ...findings)
}

function anomaly(ctx: Context) {
  const data = ctx.machine.anomaly
  return report("anomaly_investigation", {
    source: "Machine-specific Isolation Forest", detail: data ? `Score issued at ${ctx.stamp(data.origin_ms)}` : "Score unavailable",
    href: `/explainability/${ctx.query.equipment_id}`, columns: ["Score", "Cutoff", "Flag", "Issue time"],
    rows: data ? [[data.anomaly_score.toFixed(6), data.anomaly_cutoff.toFixed(6),
      data.is_anomaly ? "Flagged" : "Below or at cutoff", ctx.stamp(data.origin_ms)]] : [],
  }, data ? ["Model explanation", `${ctx.query.equipment_id}'s anomaly score was ${data.anomaly_score.toFixed(6)}. It ${data.is_anomaly ? "exceeds" : "is at or below"} the machine cutoff of ${data.anomaly_cutoff.toFixed(6)}.`]
    : ["Unknown", "No anomaly score is available at this time."])
}

function modelInformation(ctx: Context) {
  const selected = ctx.source.policies[ctx.query.horizon_minutes]
  const metric = ctx.policies.find(row => row.selected && row.horizon_minutes === ctx.query.horizon_minutes)
  const findings: Statement[] = [["Model explanation", `The ${ctx.query.horizon_minutes}-minute forecast uses ${algorithmName(selected.algorithm)} (${scopeName(selected.scope)}). An alert appears when probability reaches ${formatPercent(selected.threshold, 2)} for ${ctx.query.equipment_id}.`]]
  if (metric) findings.push(["Calculated statistic", `The selected cutoff policy reached ${formatPercent(metric.precision, 2)} fleet precision and ${formatPercent(metric.recall, 2)} fleet recall in the pre-replay cutoff comparison.`])
  return report("model_information", {
    source: "Frozen model policy and pre-replay validation", href: "/validation",
    detail: "Precision measures the share of alerts that were positive. Recall measures the share of positives that alerted.",
    columns: ["Metric", "Value"], rows: [["Classifier", algorithmName(selected.algorithm)], ["Training scope", scopeName(selected.scope)],
      ["Machine cutoff", formatPercent(selected.threshold, 2)], ["Validation precision", formatPercent(metric?.precision, 2)],
      ["Validation recall", formatPercent(metric?.recall, 2)], ["Validation F1", formatPercent(metric?.f1, 2)]],
  }, ...findings)
}

function validateEvidence(ctx: Context) {
  const row: Event | undefined = ctx.events.find(event => ctx.query.csv_line == null ? event.csv_line != null : event.csv_line === ctx.query.csv_line)
  return report("evidence_validation", {
    source: "Source CSV line from the verified replay archive", href: `/investigation/${ctx.query.equipment_id}`,
    detail: "Open intervals expose readings through the answer time. Closing counter and speed values become available when the interval closes.",
    columns: ["Field", "Evidence"], rows: row ? [["Source CSV line", formatCount(row.csv_line)],
      ["Start", ctx.stamp(row.start_ms)], ["Observed through", ctx.stamp(row.observed_end_ms)], ["State", stateName(row.state)],
      ["Alarm", alarmsLabel(row.logged_alarm)], ["Reading status", row.closed ? "Closed" : "Open"],
      ["pi", formatCount(row.pi)], ["po", formatCount(row.po)], ["Reported speed (cartons/h)", row.reported_speed?.toString() ?? "Unavailable"],
      ["Carton delta", formatCount(row.output_delta)]] : [],
  }, row ? ["Observation", `CSV line ${formatCount(row.csv_line)} is visible for ${ctx.query.equipment_id}. It records ${stateName(row.state).toLowerCase()} starting at ${ctx.stamp(row.start_ms)} with alarm ${alarmsLabel(row.logged_alarm)}.`]
    : ["Unknown", "No matching source row is visible for this machine and lookback at the answer time."])
}

const implementations: Record<ToolName, (ctx: Context) => ToolResult> = {
  machine_status: machineStatus, fleet_comparison: fleetComparison, forecast_retrieval: forecastRetrieval,
  historical_analysis: history, alarm_investigation: alarms, event_investigation: events,
  shap_explanation: shap, anomaly_investigation: anomaly, model_information: modelInformation, evidence_validation: validateEvidence,
}

export function runTool(name: ToolName, ctx: Context) {
  return implementations[name](ctx)
}
