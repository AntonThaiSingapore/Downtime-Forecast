import type { ReplayManifest } from "../replay-types.ts"
import { QUESTION_LIMIT, type CopilotQuestion, type ToolName } from "./types.ts"

const DEFAULT_LOOKBACK = 180
const MAX_LOOKBACK = 1440
const hourWords = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve"]

function durationMinutes(amount: string, unit: string) {
  const quantity = amount === "a" || amount === "an" ? 1
    : /^\d/.test(amount) ? Number(amount) : hourWords.indexOf(amount)
  return quantity * (unit.startsWith("h") ? 60 : unit.startsWith("d") ? 1440 : 1)
}

export function parseQuestion(value: unknown, manifest: ReplayManifest): CopilotQuestion | { error: string } {
  if (!value || typeof value !== "object" || Array.isArray(value)) return { error: "Enter a question and choose a machine." }
  const input = value as Record<string, unknown>
  const text = typeof input.question === "string" ? input.question.trim() : ""
  if (!text || text.length > QUESTION_LIMIT) return { error: `Enter a question of up to ${QUESTION_LIMIT} characters.` }
  const at = input.at_ms
  if (typeof at !== "number" || !Number.isSafeInteger(at) || at < manifest.start_ms || at >= manifest.end_ms) {
    return { error: "Choose a dashboard time within Day 1–Day 10." }
  }
  if (typeof input.equipment_id !== "string" || !manifest.machine_ids.includes(input.equipment_id)) {
    return { error: "Choose a machine from s_1 through s_5." }
  }
  if (input.horizon_minutes !== 60 && input.horizon_minutes !== 120) return { error: "Choose a one- or two-hour forecast." }
  if (input.mode !== undefined && input.mode !== "deterministic" && input.mode !== "live_ai") return { error: "Choose an answer mode." }

  const named = new Set(Array.from(text.matchAll(/\bs[_ -]?(\d+)\b|\bmachine\s+(\d+)\b/gi), match => `s_${match[1] ?? match[2]}`))
  const equipment = named.values().next().value ?? input.equipment_id
  if (named.size > 1) return { error: "Ask about one named machine or ask for a fleet comparison." }
  if (!manifest.machine_ids.includes(equipment)) return { error: "The replay covers machines s_1 through s_5." }

  const lower = text.toLowerCase()
  const lookback = lower.match(/\b(?:last|past|previous|preceding)\s+(?:(\d+(?:\.\d+)?|[a-z-]+)\s*)?(hours?|hrs?|h|minutes?|mins?|m|days?)\b/)
  const minutes = lookback ? durationMinutes(lookback[1] ?? "one", lookback[2]) : DEFAULT_LOOKBACK
  if (!Number.isInteger(minutes) || minutes < 1 || minutes > MAX_LOOKBACK
    || /\b(?:last|past|previous)\s+(?:(?:\w+|\d+)\s+)?(?:seconds?|weeks?|months?|years?|shifts?)\b/.test(lower)) {
    return { error: "Choose a historical lookback from 1 minute to 24 hours, ending at the dashboard time." }
  }

  const next = lower.match(/\bnext\s+(?:(\d+(?:\.\d+)?|[a-z-]+)\s*)?(hours?|hrs?|h|minutes?|mins?|m|days?)\b/)
  const horizon = lower.match(/\b(\d+|[a-z]+)-hour\s+(?:risk|forecast|model|probability)\b/)
  const forecastMinutes = next ? durationMinutes(next[1] ?? "one", next[2]) : horizon ? durationMinutes(horizon[1], "hours") : input.horizon_minutes
  if (forecastMinutes !== 60 && forecastMinutes !== 120) return { error: "Choose a one- or two-hour forecast." }
  const csv = lower.match(/\b(?:line|row)\s*#?\s*([\d,]+)\b/)
  const line = csv ? Number(csv[1].replaceAll(",", "")) : null
  if (line != null && (!Number.isSafeInteger(line) || line < 2)) return { error: "Enter a valid source CSV line." }
  return {
    question: text, equipment_id: equipment, at_ms: at,
    horizon_minutes: forecastMinutes,
    lookback_minutes: minutes, csv_line: line, alarm_code: text.match(/\bA_\d{3}\b/i)?.[0].toUpperCase() ?? null,
    mode: input.mode === "live_ai" ? "live_ai" : "deterministic",
  }
}

export function selectTools(query: CopilotQuestion): ToolName[] {
  const text = query.question.toLowerCase()
  const selected: ToolName[] = []
  if (query.csv_line != null || /\b(?:verify|validate|trace)\b.*\b(?:evidence|record|source|row|event|log)\b/.test(text)) selected.push("evidence_validation")
  if (/\b(?:fleet|which machine|most attention|highest (?:downtime )?risk|prioriti[sz]e|compare.*machines?|priority)\b/.test(text)) selected.push("fleet_comparison")
  const explain = /\b(?:shap|features?|drivers?|contribut\w*|why.*(?:risk|probability|forecast)|(?:risk|probability|forecast).*increas\w*)\b/.test(text)
  const model = /\b(?:model performance|how well|how accurate|accuracy|precision|recall|f1|classifier|validation|which model)\b/.test(text)
  if (model) selected.push("model_information")
  if (explain || (!model && /\b(?:risk|probability|forecast|cutoff|threshold|alert)\b/.test(text) && !selected.includes("fleet_comparison"))) {
    selected.push("forecast_retrieval")
  }
  if (explain) selected.push("shap_explanation")
  if (/\b(?:anomal\w*|unusual\w*|abnormal\w*|outlier\w*|isolation forest)\b/.test(text)) selected.push("anomaly_investigation")
  if (/\b(?:history|historical|how (?:much|long)|accumulat\w*|performance loss|happened|downtime total|durations?)\b/.test(text)) {
    selected.push("historical_analysis")
  }
  if (query.alarm_code || /\b(?:alarms?|fault codes?)\b/.test(text)) selected.push("alarm_investigation")
  if (/\b(?:events?|transitions?|what happened|investigat\w*|root cause|verify next|inspect\w*|why.*(?:risk|probability|forecast|stop\w*))\b/.test(text)) selected.push("event_investigation")
  if (/\b(?:state|status|currently|running|operating|what.*doing)\b/.test(text)) selected.push("machine_status")
  return selected
}
