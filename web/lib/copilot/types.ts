import type { Clock, Horizon } from "../types.ts"

export const tools = {
  machine_status: ["Machine status", "Retrieve the selected machine's state, elapsed time and recorded alarm."],
  fleet_comparison: ["Fleet comparison", "Rank the five machines by the selected forecast horizon and show the alerts."],
  forecast_retrieval: ["Forecast retrieval", "Retrieve the selected machine's probability, cutoff, issue time and previous same-horizon forecast."],
  historical_analysis: ["Historical analysis", "Calculate past state seconds, unscheduled downtime and performance loss over the requested lookback."],
  alarm_investigation: ["Alarm investigation", "Count observed alarm activations and show recent activation times."],
  event_investigation: ["Event investigation", "Retrieve state transitions, recent event intervals and their source CSV lines."],
  shap_explanation: ["SHAP explanation", "Explain the current probability and how feature contributions changed since the previous forecast."],
  anomaly_investigation: ["Anomaly investigation", "Retrieve the Isolation Forest score, cutoff and timestamp."],
  model_information: ["Model information", "Describe the frozen classifier, alert rule and pre-replay October validation."],
  evidence_validation: ["Evidence validation", "Verify a requested source CSV line or the latest event visible for the selected machine."],
} as const

export type ToolName = keyof typeof tools
export type AnswerMode = "deterministic" | "live_ai"
export type FindingKind = "Observation" | "Calculated statistic" | "ML prediction" | "Model explanation"
  | "Hypothesis" | "Suggested investigation" | "Unknown"

export const QUESTION_LIMIT = 400
export type CopilotQuestion = {
  question: string
  equipment_id: string
  at_ms: number
  horizon_minutes: Horizon
  lookback_minutes: number
  csv_line: number | null
  alarm_code: string | null
  mode: AnswerMode
}

export type Evidence = {
  id: ToolName
  source: string
  detail: string
  columns: string[]
  rows: string[][]
  href: string
}

export type Finding = { id: string; kind: FindingKind; text: string; evidence_id: ToolName | null }
export type ToolResult = { evidence: Evidence; findings: Finding[] }
export type CopilotAnswer = {
  context: { clock: Clock; equipment_id: string; horizon_minutes: Horizon; lookback_minutes: number }
  question: string
  mode: AnswerMode
  fallback?: string
  tools: ToolName[]
  findings: Finding[]
  evidence: Evidence[]
  usage?: { api_requests: number; input_tokens: number; output_tokens: number }
}
