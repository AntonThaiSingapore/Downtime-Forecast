import type { Clock, Event, Feature, Horizon, Machine, MachineState, Trigger } from "./types"

export type ReplayManifest = {
  schema_version: 1
  start_ms: number
  end_ms: number
  timezone: string
  offset_ms: number
  machine_ids: string[]
  features: Exclude<Feature, "equipment_id">[]
  archive_sha256: string
}

export type ReplayFrame = {
  clock: Clock
  machines: (Machine & { recent_disruption_seconds_60m: number | null })[]
}

type Interval = Omit<Event, "observed_end_ms" | "closed"> & {
  end_ms: number
  state_start_ms: number
  state: MachineState
  previous_start_ms: number | null
}

type SavedPrediction = {
  probability: number
  reference_probability: number
  shap: (number | null)[]
  outcome: {
    target: number | null
    operational_downtime_ms: number | null
    outcome_status: string
  } | null
}

export type SavedOrigin = {
  origin_ms: number
  trigger_type: Trigger
  observations: (MachineState | number | null)[]
  anomaly_score: number
  predictions: [SavedPrediction, SavedPrediction]
}

export type ReplayMachine = {
  equipment_id: string
  intervals: Interval[]
  transitions: Machine["transitions"]
  alarms: { start_ms: number; alarm_code: string }[]
  policies: Record<Horizon, { algorithm: string; scope: string; threshold: number }>
  anomaly_cutoff: number
  forecasts: SavedOrigin[]
}

export type ReplayArchive = { schema_version: 1; machines: ReplayMachine[] }
