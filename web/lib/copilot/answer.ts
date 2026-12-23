import { withForecastHorizon } from "../format.ts"
import { type copilotContext, runTool } from "./evidence.ts"
import { selectTools } from "./question.ts"
import type { CopilotAnswer, Finding, ToolResult } from "./types.ts"

type Context = ReturnType<typeof copilotContext>

export function buildAnswer(
  ctx: Context, results: ToolResult[], selection?: Finding[], usage?: CopilotAnswer["usage"],
): CopilotAnswer {
  const { question, equipment_id, horizon_minutes, lookback_minutes } = ctx.query
  const evidence = results.map(({ evidence }) => evidence.href === "/validation" ? evidence
    : { ...evidence, href: withForecastHorizon(evidence.href, horizon_minutes) })
  const claims = results.flatMap(result => result.findings)
  const findings = selection ? [...selection, ...claims.filter(row => row.kind === "Unknown" && !selection.includes(row))] : claims
  if (!findings.length) findings.push({
    id: "unsupported", kind: "Unknown", evidence_id: null,
    text: "The available tools cover machine states, forecasts, alarms, recent events, unusual patterns and model validation. Try asking about one of those topics.",
  })
  if (/\b(?:root cause|mechanic\w* cause|diagnos\w*|meaning|what does.*mean|why.*stop\w*|repair\w*|oem|reset|override)\b/i.test(question)) {
    findings.push({
      id: "equipment_knowledge", kind: "Unknown", evidence_id: null,
      text: "Equipment-specific alarm meanings, causes and actions require verified equipment documentation or a maintenance record.",
    })
  }
  return {
    context: { clock: ctx.clock, equipment_id, horizon_minutes, lookback_minutes }, question,
    mode: selection ? "live_ai" : "deterministic", tools: evidence.map(item => item.id), findings, evidence, usage,
  }
}

export function deterministicAnswer(ctx: Context, fallback?: string) {
  return { ...buildAnswer(ctx, selectTools(ctx.query).map(name => runTool(name, ctx))), fallback }
}
