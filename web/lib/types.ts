export type Horizon = 60 | 120
export type Period = "independent_test" | "replay"
export type MachineState = "production" | "idle" | "scheduled_downtime" | "downtime" | "performance_loss"
export type Trigger = "scheduled" | "event" | "both"

export const featureKeys = [
  "current_state", "state_elapsed_seconds", "unscheduled_downtime_seconds_15m",
  "performance_loss_seconds_15m", "unscheduled_downtime_seconds_60m", "performance_loss_seconds_60m",
  "downtime_start_count_60m", "alarm_activation_count_60m", "output_cartons_per_hour_60m",
  "counter_measured_seconds_60m", "latest_reported_speed", "latest_speed_age_seconds", "equipment_id",
] as const
export type Feature = typeof featureKeys[number]

export type Risk = {
  origin_ms: number
  horizon_minutes: Horizon
  probability: number
  threshold: number
  alert: boolean
  trigger_type: Trigger
}
export type Forecast = Risk & {
  algorithm: string
  scope: string
  reference_probability: number
  current_state: MachineState
} & Partial<Record<Exclude<Feature, "current_state" | "equipment_id">, number | null>>
  & Record<`shap_${Feature}`, number | null>

export type Anomaly = {
  origin_ms: number
  anomaly_score: number
  anomaly_cutoff: number
  is_anomaly: boolean
}
export type Clock = { day: number; at_ms: number; since_ms: number; timezone: string }
export type Event = {
  start_ms: number
  observed_end_ms: number
  closed: boolean
  state: MachineState
  logged_alarm: string | null
  csv_line: number | null
  reported_speed: number | null
  pi: number | null
  po: number | null
  output_delta: number | null
}
export type Machine = {
  equipment_id: string
  state: { state: MachineState; state_start_ms: number; logged_alarm: string | null } | null
  forecasts: Partial<Record<Horizon, Forecast>>
  anomaly: Anomaly | null
  risk_history: Risk[]
  retrospective: {
    origin_ms: number; horizon_minutes: Horizon; window_end_ms: number; probability: number;
    alert: boolean; target: number | null; operational_downtime_ms: number | null; outcome_status: string
  }[]
  events: Event[]
  transitions: { transition_ms: number; previous_state: MachineState; new_state: MachineState; csv_line: number | null }[]
  alarm_counts: { alarm_code: string; activations: number }[]
  bins: { start_ms: number; end_ms: number; run_seconds: number | null; downtime_seconds: number | null; loss_seconds: number | null; cartons: number | null }[]
}

export type Metrics = {
  period: Period; horizon_minutes: Horizon; algorithm: string; scope: string; policy: string;
  cohort_type: string; cohort: string; eligible_origins: number; scored_origins: number; labeled_origins: number;
  prediction_coverage: number; outcome_coverage: number; positive_rate: number;
  precision: number; recall: number; f1: number; accuracy: number;
  average_precision: number; roc_auc: number; brier_score: number; raw_brier_score: number;
  true_positive: number; false_positive: number; false_negative: number; true_negative: number;
}
export type GlobalShap = { horizon_minutes: Horizon; equipment_id: string; feature: Feature; mean_abs_shap: number; rank: number }
export type Permutation = { horizon_minutes: Horizon; feature: Feature; mean_ap_drop: number; mean_brier_increase: number }
export type CurvePoint = [x: number, y: number]
export type Validation = {
  metrics: Metrics[]
  workload: {
    period: Period; horizon_minutes: Horizon; false_alert_runs: number; alert_runs: number;
    episodes_warned: number; episodes_with_forecast_opportunity: number; median_lead_seconds: number;
  }[]
  candidates: { horizon_minutes: Horizon; algorithm: string; scope: string; average_precision: number; brier_score: number }[]
  policies: {
    horizon_minutes: Horizon; algorithm: string; scope: string; policy: string;
    precision: number; recall: number; f1: number; selected: boolean;
  }[]
  calibration: {
    period: Period; horizon_minutes: Horizon; score_type: "raw" | "calibrated";
    mean_probability: number; observed_positive_rate: number; labeled_origins: number;
  }[]
  curves: Record<Period, Record<Horizon, { pr: CurvePoint[]; roc: CurvePoint[] }>>
  global_shap: GlobalShap[]
  permutation: Permutation[]
}
export type Snapshot = { schema_version: 1; clock: Clock; machines: Machine[]; validation: Validation }
