import { DAY_MS } from "./replay-clock.ts"
import { featureKeys, type Clock, type Feature, type Forecast, type Horizon, type MachineState, type Trigger } from "./types.ts"

const locale = "en-SG"
const clock = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Singapore", hourCycle: "h23", hour: "2-digit", minute: "2-digit",
})
const preciseClock = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Singapore", hourCycle: "h23", hour: "2-digit", minute: "2-digit", second: "2-digit",
  fractionalSecondDigits: 3,
})
const secondsClock = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Singapore", hourCycle: "h23", hour: "2-digit", minute: "2-digit", second: "2-digit",
})
const integer = new Intl.NumberFormat(locale, { maximumFractionDigits: 0 })

export const formatClock = (ms: number, precise = false) => (precise ? preciseClock : clock).format(ms)
export const formatReplayClock = (ms: number) => secondsClock.format(ms)

export function formatEvidenceClock(ms: number, current: Clock, precise = false, formatDay = (day: number) => `Day ${day}`) {
  const offset = 8 * 3600_000
  const day = current.day + Math.floor((ms + offset) / DAY_MS) - Math.floor((current.at_ms + offset) / DAY_MS)
  const time = formatClock(ms, precise)
  if (day === current.day) return time
  if (day < 1) return `Before ${formatDay(1)} · ${time}`
  if (day > 10) return `After ${formatDay(10)} · ${time}`
  return `${formatDay(day)} · ${time}`
}
export const formatCount = (value: number | null | undefined) => value == null ? "Unavailable" : integer.format(value)
export const formatPercent = (value: number | null | undefined, digits = 1) =>
  value == null ? "Unavailable" : `${(100 * value).toFixed(digits)}%`
export const formatPoints = (value: number, digits = 2) => `${value > 0 ? "+" : ""}${(100 * value).toFixed(digits)} pp`

export function withForecastHorizon(path: string, horizon: Horizon) {
  return horizon === 60 ? `${path}?horizon=60` : path
}

export const stateNames: Record<MachineState, string> = {
  production: "Production", idle: "Idle", scheduled_downtime: "Scheduled downtime",
  downtime: "Unscheduled downtime", performance_loss: "Performance loss",
}
export const stateName = (state: MachineState | null | undefined) => state ? stateNames[state] : "Unknown"
export const alarmsLabel = (code: string | null | undefined) => code == null ? "Unknown" : code === "A_000" ? "None active" : code
export const triggerName = (trigger: Trigger) => ({
  scheduled: "Scheduled", event: "New event", both: "Scheduled + event",
})[trigger]
const algorithmNames: Record<string, string> = {
  random_forest: "Random forest", xgboost: "XGBoost", logistic_regression: "Logistic regression",
  prevalence: "Prevalence", persistence: "Persistence",
}
export const algorithmName = (algorithm: string) => algorithmNames[algorithm] ?? algorithm
const scopeNames: Record<string, string> = {
  pooled: "Fleet", pooled_with_machine: "Fleet + machine ID", per_machine: "Per machine",
}
export const scopeName = (scope: string) => scopeNames[scope] ?? scope

export function duration(seconds: number | null | undefined, showElapsedSeconds = false): string {
  if (seconds == null) return "Unavailable"
  if (seconds < 60) return `${Math.floor(seconds)}s`
  const hours = Math.floor(seconds / 3600)
  const minutes = Math.floor(seconds / 60) % 60
  const remaining = Math.floor(seconds % 60)
  if (hours === 0) return `${minutes}m ${remaining}s`
  return `${hours}h ${minutes}m${showElapsedSeconds ? ` ${remaining}s` : ""}`
}

export const featureLabels: Record<Feature, string> = {
  current_state: "Current state",
  state_elapsed_seconds: "Time in current state",
  unscheduled_downtime_seconds_15m: "Downtime · 15 min",
  performance_loss_seconds_15m: "Performance loss · 15 min",
  unscheduled_downtime_seconds_60m: "Downtime · 60 min",
  performance_loss_seconds_60m: "Performance loss · 60 min",
  downtime_start_count_60m: "Downtime starts · 60 min",
  alarm_activation_count_60m: "Alarm activations · 60 min",
  output_cartons_per_hour_60m: "Output rate · 60 min",
  counter_measured_seconds_60m: "Counter measurement time",
  latest_reported_speed: "Latest recorded speed",
  latest_speed_age_seconds: "Age of speed reading",
  equipment_id: "Machine ID",
}

export function inputAvailability(forecast: Forecast | undefined) {
  if (!forecast) return "Unavailable"
  const observed = featureKeys.filter(key => key !== "equipment_id" && forecast[key] != null).length
  return `${observed} / ${featureKeys.length - 1} available`
}

export function contributions(forecast: Forecast, machine: string) {
  return featureKeys.flatMap(key => {
    const change = forecast[`shap_${key}`]
    if (change == null) return []
    const value = key === "equipment_id" ? machine : forecast[key]
    const measurement = key === "current_state" ? stateName(forecast.current_state)
      : typeof value !== "number" ? value ?? "Unavailable"
      : key.includes("seconds") ? duration(value)
      : key.includes("speed") || key.includes("per_hour") ? `${formatCount(value)} cartons/h`
      : formatCount(value)
    return [{ key, label: featureLabels[key], change, measurement }]
  }).sort((a, b) => Math.abs(b.change) - Math.abs(a.change))
}
