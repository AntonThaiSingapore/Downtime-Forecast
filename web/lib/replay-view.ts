import { replayDay } from "./replay-clock.ts"
import type { ReplayArchive, ReplayFrame, ReplayMachine, ReplayManifest, SavedOrigin } from "./replay-types"
import type { Event, Forecast, Horizon, Machine, MachineState, Risk } from "./types"

const HISTORY_MINUTES = 180
const BUCKET_MS = 30 * 60_000
const horizons: Horizon[] = [60, 120]

// The insertion index after a timestamp includes every entry with that exact time.
export function upperBound<T>(rows: readonly T[], value: number, key: (row: T) => number): number {
  let left = 0, right = rows.length
  while (left < right) {
    const middle = Math.floor((left + right) / 2)
    if (key(rows[middle]) <= value) left = middle + 1
    else right = middle
  }
  return left
}

function risk(machine: ReplayMachine, row: SavedOrigin, position: number): Risk {
  const horizon = horizons[position]
  const threshold = machine.policies[horizon].threshold
  const probability = row.predictions[position].probability
  return {
    origin_ms: row.origin_ms, horizon_minutes: horizon, trigger_type: row.trigger_type,
    probability, threshold, alert: probability >= threshold,
  }
}

function explainedRisk(machine: ReplayMachine, row: SavedOrigin, position: number, manifest: ReplayManifest): Forecast {
  const features = Object.fromEntries(manifest.features.map((name, index) => [name, row.observations[index]]))
  const prediction = row.predictions[position]
  const shap = Object.fromEntries([...manifest.features, "equipment_id"]
    .map((name, index) => [`shap_${name}`, prediction.shap[index]]))
  return {
    ...risk(machine, row, position), ...machine.policies[horizons[position]], ...features, ...shap,
    current_state: row.observations[0] as MachineState, reference_probability: prediction.reference_probability,
  } as Forecast
}

export function forecastAtOrBefore(machine: ReplayMachine, at: number, horizon: Horizon, manifest: ReplayManifest) {
  const origin = machine.forecasts[upperBound(machine.forecasts, at, row => row.origin_ms) - 1]
  return origin ? explainedRisk(machine, origin, horizons.indexOf(horizon), manifest) : undefined
}

export function overlapMs(start: number, end: number, from: number, to: number) {
  return Math.max(0, Math.min(end, to) - Math.max(start, from))
}

function observedEvent(row: ReplayMachine["intervals"][number], at: number): Event {
  const closed = row.end_ms <= at
  return {
    start_ms: row.start_ms, observed_end_ms: Math.min(row.end_ms, at), closed,
    state: row.state, logged_alarm: row.logged_alarm, csv_line: row.csv_line,
    reported_speed: closed ? row.reported_speed : null,
    pi: closed ? row.pi : null,
    po: closed ? row.po : null,
    output_delta: closed ? row.output_delta : null,
  }
}

function observedWindow(intervals: ReplayMachine["intervals"], from: number, to: number): Machine["bins"][number] {
  let covered = 0, running = 0, downtime = 0, loss = 0
  let cartons: number | null = null
  for (const row of intervals) {
    const overlap = overlapMs(row.start_ms, row.end_ms, from, to)
    covered += overlap
    if (row.state === "production") running += overlap
    if (row.state === "downtime") downtime += overlap
    if (row.state === "performance_loss") loss += overlap
    if (row.output_delta != null && row.previous_start_ms != null && row.previous_start_ms >= from && row.end_ms <= to) {
      cartons = (cartons ?? 0) + row.output_delta
    }
  }
  const complete = covered === to - from
  return {
    start_ms: from, end_ms: to, cartons,
    run_seconds: complete ? running / 1000 : null,
    downtime_seconds: complete ? downtime / 1000 : null,
    loss_seconds: complete ? loss / 1000 : null,
  }
}

function historyBuckets(intervals: ReplayMachine["intervals"], since: number, at: number): Machine["bins"] {
  const result: Machine["bins"] = []
  for (let from = since; from < at; from += BUCKET_MS) {
    result.push(observedWindow(intervals, from, Math.min(at, from + BUCKET_MS)))
  }
  return result
}

export function observedAlarms(machine: ReplayMachine, since: number, at: number) {
  return machine.alarms.slice(upperBound(machine.alarms, since, row => row.start_ms),
    upperBound(machine.alarms, at, row => row.start_ms))
}

function machineAt(machine: ReplayMachine, since: number, at: number, manifest: ReplayManifest): ReplayFrame["machines"][number] {
  const intervalEnd = upperBound(machine.intervals, at, row => row.start_ms)
  const lastInterval = machine.intervals[intervalEnd - 1]
  const state = lastInterval && lastInterval.end_ms > at
    ? { state: lastInterval.state, state_start_ms: lastInterval.state_start_ms, logged_alarm: lastInterval.logged_alarm }
    : null
  const intervals = machine.intervals.slice(upperBound(machine.intervals, since, row => row.end_ms), intervalEnd)
  const lastHour = observedWindow(intervals, at - 60 * 60_000, at)
  const forecastEnd = upperBound(machine.forecasts, at, row => row.origin_ms)
  const latest = machine.forecasts[forecastEnd - 1]
  const recent = machine.forecasts.slice(upperBound(machine.forecasts, since - 1, row => row.origin_ms), forecastEnd)
  const forecasts: Machine["forecasts"] = {}
  if (state && latest) {
    for (const [position, horizon] of horizons.entries()) {
      if (at < latest.origin_ms + horizon * 60_000) forecasts[horizon] = explainedRisk(machine, latest, position, manifest)
    }
  }
  const retrospective = recent.flatMap(row => row.predictions.flatMap(({ outcome }, position) => {
    const window_end_ms = row.origin_ms + horizons[position] * 60_000
    return outcome && window_end_ms <= at ? [{ ...risk(machine, row, position), window_end_ms, ...outcome }] : []
  })).sort((a, b) => b.origin_ms - a.origin_ms || a.horizon_minutes - b.horizon_minutes)
  const alarmCounts = new Map<string, number>()
  for (const row of observedAlarms(machine, since, at)) {
    alarmCounts.set(row.alarm_code, 1 + (alarmCounts.get(row.alarm_code) ?? 0))
  }
  return {
    equipment_id: machine.equipment_id, state, forecasts, retrospective,
    recent_disruption_seconds_60m: lastHour.downtime_seconds == null || lastHour.loss_seconds == null
      ? null : lastHour.downtime_seconds + lastHour.loss_seconds,
    anomaly: state && latest ? {
      origin_ms: latest.origin_ms, anomaly_score: latest.anomaly_score,
      anomaly_cutoff: machine.anomaly_cutoff, is_anomaly: latest.anomaly_score > machine.anomaly_cutoff,
    } : null,
    risk_history: recent.flatMap(row => horizons.map((_, position) => risk(machine, row, position))),
    events: intervals.toReversed().map(row => observedEvent(row, at)),
    transitions: machine.transitions.slice(upperBound(machine.transitions, since, row => row.transition_ms),
      upperBound(machine.transitions, at, row => row.transition_ms)).toReversed(),
    alarm_counts: Array.from(alarmCounts, ([alarm_code, activations]) => ({ alarm_code, activations }))
      .sort((a, b) => b.activations - a.activations || a.alarm_code.localeCompare(b.alarm_code)),
    bins: historyBuckets(intervals, since, at),
  }
}

export function replayFrame(archive: ReplayArchive, manifest: ReplayManifest, at: number, historyMinutes = HISTORY_MINUTES): ReplayFrame {
  const since = Math.max(manifest.start_ms, at - Math.max(60, historyMinutes) * 60_000)
  return {
    clock: { day: replayDay(manifest, at), at_ms: at, since_ms: since, timezone: manifest.timezone },
    machines: archive.machines.map(machine => machineAt(machine, since, at, manifest)),
  }
}
