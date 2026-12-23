import "server-only"

import { runAgent } from "./agent.ts"
import { deterministicAnswer } from "./answer.ts"
import type { copilotContext } from "./evidence.ts"

const LIVE_WINDOW_MS = 60_000
const LIVE_REQUESTS_PER_WINDOW = 3
const LIVE_TIMEOUT_MS = 12_000
const recent: number[] = []
let running = false

function liveConfig() {
  const apiKey = process.env.OPENAI_API_KEY
  const model = process.env.COPILOT_OPENAI_MODEL
  return process.env.COPILOT_ALLOW_LIVE_AI === "1" && apiKey && model ? { apiKey, model } : null
}

export const liveAiAvailable = () => liveConfig() != null

export async function answerQuestion(ctx: ReturnType<typeof copilotContext>, requestSignal: AbortSignal) {
  if (ctx.query.mode === "deterministic") return deterministicAnswer(ctx)
  const config = liveConfig()
  if (!config) return deterministicAnswer(ctx, "Live AI is disabled. This answer uses the analytical tools directly.")

  const now = Date.now()
  while (recent.length && recent[0] <= now - LIVE_WINDOW_MS) recent.shift()
  if (running || recent.length >= LIVE_REQUESTS_PER_WINDOW) {
    return deterministicAnswer(ctx, "Live AI is busy. This answer uses the analytical tools directly.")
  }
  recent.push(now)
  running = true
  try {
    const signal = AbortSignal.any([requestSignal, AbortSignal.timeout(LIVE_TIMEOUT_MS)])
    return await runAgent(ctx, async (body, signal) => {
      const response = await fetch("https://api.openai.com/v1/responses", {
        method: "POST", headers: { Authorization: `Bearer ${config.apiKey}`, "Content-Type": "application/json" },
        body: JSON.stringify({ ...body, model: config.model }), cache: "no-store", signal,
      })
      if (!response.ok) throw new Error("Live AI response unavailable")
      return response.json()
    }, signal)
  } catch {
    return deterministicAnswer(ctx, "Live AI could not complete the evidence check. This answer uses the analytical tools directly.")
  } finally {
    running = false
  }
}
