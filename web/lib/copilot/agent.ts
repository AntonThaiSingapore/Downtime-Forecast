import { buildAnswer } from "./answer.ts"
import { type copilotContext, runTool } from "./evidence.ts"
import { tools, type Finding, type ToolName } from "./types.ts"

type Context = ReturnType<typeof copilotContext>
export type ResponsesRequest = (body: Record<string, unknown>, signal: AbortSignal) => Promise<unknown>

const MAX_TOOLS = 4
const MAX_FINDINGS = 10
const MAX_OUTPUT_TOKENS = 800
const toolDefinitions = Object.entries(tools).map(([name, [, description]]) => ({
  type: "function", name, description, strict: true,
  parameters: { type: "object", properties: {}, required: [], additionalProperties: false },
}))

function isObject(value: unknown): value is Record<string, unknown> {
  return value != null && typeof value === "object" && !Array.isArray(value)
}

function received(value: unknown) {
  if (!isObject(value) || value.status !== "completed" || !Array.isArray(value.output) || !value.output.every(isObject)) {
    throw new Error("Incomplete AI response")
  }
  return { output: value.output as Record<string, unknown>[], usage: isObject(value.usage) ? value.usage : {} }
}

function parseToolCall(item: Record<string, unknown>) {
  if (typeof item.name !== "string" || !Object.hasOwn(tools, item.name)
    || typeof item.call_id !== "string" || !item.call_id || typeof item.arguments !== "string") {
    throw new Error("Unexpected AI tool call")
  }
  const args: unknown = JSON.parse(item.arguments)
  if (!isObject(args) || Object.keys(args).length) throw new Error("The answer context is fixed by the request")
  return { name: item.name as ToolName, id: item.call_id }
}

function validatedSelection(output: Record<string, unknown>[], claims: Map<string, Finding>) {
  const messages = output.filter(item => item.type === "message")
  const content: unknown = messages.length === 1 ? messages[0].content : null
  if (!Array.isArray(content) || content.length !== 1 || content[0]?.type !== "output_text" || typeof content[0].text !== "string") {
    throw new Error("AI finding selection unavailable")
  }
  const selection: unknown = JSON.parse(content[0].text)
  if (!isObject(selection) || Object.keys(selection).length !== 1 || !Array.isArray(selection.finding_ids)
    || !selection.finding_ids.length || selection.finding_ids.length > MAX_FINDINGS
    || new Set(selection.finding_ids).size !== selection.finding_ids.length) {
    throw new Error("Invalid finding selection")
  }
  return selection.finding_ids.map(id => {
    const claim = typeof id === "string" ? claims.get(id) : undefined
    if (!claim?.evidence_id) throw new Error("Finding has no matching evidence")
    return claim
  })
}

export async function runAgent(ctx: Context, send: ResponsesRequest, signal: AbortSignal) {
  const input = [{ role: "user", content: JSON.stringify(ctx.query) }]
  const options = { store: false, max_output_tokens: MAX_OUTPUT_TOKENS, tools: toolDefinitions }
  const first = received(await send({
    ...options, input, tool_choice: "required", include: ["reasoning.encrypted_content"],
    instructions: "Select up to four different analytical tools for the question. All tools use the same machine, as-of time, horizon and lookback set by the application. Use only the tools, with empty arguments.",
  }, signal))
  const calls = first.output.filter(item => item.type === "function_call")
  if (!calls.length || calls.length > MAX_TOOLS) throw new Error("No valid bounded tool plan")
  const plan = calls.map(parseToolCall)
  if (new Set(plan.map(call => call.name)).size !== plan.length || new Set(plan.map(call => call.id)).size !== plan.length) {
    throw new Error("Repeated tool call")
  }
  const results = plan.map(call => runTool(call.name, ctx))
  const claims = new Map(results.flatMap(result => result.findings.map(row => [row.id, row] as const)))
  const second = received(await send({
    ...options, tool_choice: "none",
    instructions: "Choose and order the verified finding IDs that answer the question. Include relevant unknowns. Return only the requested JSON field.",
    input: [...input, ...first.output, ...plan.map(({ id }, index) => ({
      type: "function_call_output", call_id: id, output: JSON.stringify(results[index].findings),
    }))],
    text: { format: { type: "json_schema", name: "copilot_findings", strict: true, schema: {
      type: "object", additionalProperties: false, required: ["finding_ids"],
      properties: { finding_ids: { type: "array", items: { type: "string", enum: Array.from(claims.keys()) } } },
    } } },
  }, signal))
  const selected = validatedSelection(second.output, claims)
  const usage = [first.usage, second.usage]
  const tokenCount = (key: string) => usage.reduce((sum, row) => sum + (typeof row[key] === "number" ? row[key] : 0), 0)
  return buildAnswer(ctx, results, selected, { api_requests: 2, input_tokens: tokenCount("input_tokens"), output_tokens: tokenCount("output_tokens") })
}
