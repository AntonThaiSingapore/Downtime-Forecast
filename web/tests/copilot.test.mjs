import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import test from "node:test"
import { gunzipSync } from "node:zlib"
import { runAgent } from "../lib/copilot/agent.ts"
import { deterministicAnswer } from "../lib/copilot/answer.ts"
import { copilotContext } from "../lib/copilot/evidence.ts"
import { parseQuestion, selectTools } from "../lib/copilot/question.ts"
import { tools } from "../lib/copilot/types.ts"

const data = name => readFileSync(new URL(`../data/${name}`, import.meta.url))
const manifest = JSON.parse(data("replay/stage_10_manifest.json"))
const archive = JSON.parse(gunzipSync(data("replay/stage_10_replay_v1.json.gz")))
const { validation } = JSON.parse(data("stage_09_snapshot.json"))
const at = Date.parse("2021-12-01T10:16:01+08:00")
const event = Date.parse("2021-12-01T10:15:58.418+08:00")
const close = Date.parse("2021-12-01T10:16:02.318+08:00")
const query = (question, options) => parseQuestion({ equipment_id: "s_1", at_ms: at, horizon_minutes: 120, question, ...options }, manifest)
function context(question, options, input = archive) {
  const request = query(question, options)
  assert.equal(request.error, undefined)
  return copilotContext(input, manifest, request, validation.policies)
}
const answer = (question, options, input) => deterministicAnswer(context(question, options, input))
const words = result => result.findings.map(finding => finding.text).join("\n")

test("all ten tools have deterministic routes and every sourced finding has a visible evidence table", () => {
  const examples = {
    machine_status: "What is the machine status?",
    fleet_comparison: "Which machine requires the most attention?",
    forecast_retrieval: "What is the forecast for the next two hours?",
    historical_analysis: "How much performance loss occurred during the last six hours?",
    alarm_investigation: "Which alarms occur most frequently?",
    event_investigation: "What happened during the previous three hours?",
    shap_explanation: "Which features contributed most to this prediction?",
    anomaly_investigation: "Is the machine behaving unusually?",
    model_information: "What was the model precision and recall?",
    evidence_validation: "Verify CSV line 122415",
  }
  assert.deepEqual(Object.keys(examples), Object.keys(tools))
  for (const [tool, question] of Object.entries(examples)) {
    const result = answer(question)
    assert.ok(result.tools.includes(tool), tool)
    assert.equal(result.mode, "deterministic")
    for (const finding of result.findings) {
      assert.ok(result.evidence.some(evidence => evidence.id === finding.evidence_id), finding.id)
    }
  }
})

test("the question pins the requested machine, horizon, time and bounded lookback", () => {
  const request = query("Why is machine s_2 showing elevated risk in the next hour?")
  assert.equal(request.equipment_id, "s_2")
  assert.equal(request.horizon_minutes, 60)
  assert.equal(request.at_ms, at)
  assert.ok(selectTools(request).includes("shap_explanation"))
  assert.equal(query("time in downtime in the last six hours").lookback_minutes, 360)
  assert.equal(query("time in downtime in the last 1.5 hours").lookback_minutes, 90)
  assert.ok(query("time in downtime in the last 25 hours").error)
  assert.ok(query("time in downtime in the last week").error)
  assert.ok(query("risk in the next 3 hours").error)
  assert.ok(query("risk", { horizon_minutes: 180 }).error)
  assert.ok(query("what happened to s_8").error)
  assert.ok(query("compare s_1 and s_2").error)
  assert.ok(query("risk", { at_ms: manifest.end_ms }).error)
  assert.ok(query("risk", { at_ms: manifest.start_ms - 1 }).error)
  assert.ok(query("x".repeat(401)).error)
})

test("forecast differences and SHAP agree with the saved probabilities on both sides of an event", () => {
  const question = "Why did the forecast probability increase?"
  const before = answer(question, { at_ms: event - 1 })
  assert.match(words(before), /71\.37%/)
  assert.doesNotMatch(words(before), /79\.47%|122,415/)
  const after = answer(question)
  assert.match(words(after), /71\.37% to 79\.47% \(\+8\.10 pp\)/)
  assert.match(words(after), /largest contribution change[^\n]+\+4\.09 pp/)
  assert.match(words(after), /10:15:58\.418 SGT, CSV line 122,415/)
  assert.ok(after.findings.some(row => row.kind === "Hypothesis" && row.text.includes("A_028")))
  assert.equal(after.context.clock.at_ms, at)
  const { forecast, prior } = context(question)
  const total = row => row.reference_probability + Object.entries(row).filter(([key]) => key.startsWith("shap_"))
    .reduce((sum, [, value]) => sum + (value ?? 0), 0)
  assert.ok(Math.abs(total(forecast) - forecast.probability) < 1e-12)
  assert.ok(Math.abs(total(prior) - prior.probability) < 1e-12)
})

test("an open source row hides its close-time values and a future source row stays absent", () => {
  const question = "Verify CSV line 122415"
  assert.equal(answer(question, { at_ms: event - 1 }).evidence[0].rows.length, 0)
  const open = Object.fromEntries(answer(question).evidence[0].rows)
  assert.equal(open["Observed through"], "10:16:01.000 SGT")
  assert.equal(open["Reading status"], "Open")
  assert.equal(open.po, "Unavailable")
  assert.equal(open["Reported speed (cartons/h)"], "Unavailable")
  const closed = Object.fromEntries(answer(question, { at_ms: close }).evidence[0].rows)
  assert.equal(closed["Reading status"], "Closed")
  assert.equal(closed["Observed through"], "10:16:02.318 SGT")
  assert.notEqual(closed.po, "Unavailable")
  assert.equal(answer(question, { equipment_id: "s_2" }).evidence[0].rows.length, 0)
})

test("changing future data leaves the earlier answer identical", () => {
  const first = structuredClone(archive.machines[0])
  const open = first.intervals.find(row => row.csv_line === 122415)
  open.end_ms -= 1
  open.po = 0
  open.reported_speed = 0
  first.forecasts.find(row => row.origin_ms > at).predictions[1].probability = 0
  first.forecasts.find(row => row.origin_ms === event).predictions[1].outcome.target = 99
  first.alarms.find(row => row.start_ms > at).alarm_code = "A_999"
  const modified = { ...archive, machines: [first, ...archive.machines.slice(1)] }
  const question = "Why did the forecast probability change? Check alarm activations, anomaly and event history, and verify CSV line 122415."
  assert.deepEqual(answer(question, {}, modified), answer(question))
})

test("past durations clip the ongoing stop and preserve missing time", () => {
  const duration = question => Object.fromEntries(answer(question).evidence[0].rows)
  assert.equal(duration("How much downtime accumulated in the last hour?")["Combined disruption"], "30.612 s")
  const six = duration("How much performance loss occurred in the last six hours?")
  assert.equal(six["Unscheduled downtime"], "615.253 s")
  assert.equal(six["Performance loss"], "3708.434 s")
  assert.equal(six["Combined disruption"], "4323.687 s")
  const early = answer("How much performance loss in the last six hours?", { at_ms: manifest.start_ms + 60_000 })
  assert.ok(early.findings.some(row => row.kind === "Unknown" && row.text.includes("21540.000")))
  const uncovered = { ...archive, machines: [{ ...archive.machines[0], intervals: [] }, ...archive.machines.slice(1)] }
  const missing = answer("How much downtime in the last hour?", {}, uncovered)
  assert.deepEqual(missing.findings.map(row => row.kind), ["Unknown"])
  assert.equal(Object.fromEntries(missing.evidence[0].rows)["Combined disruption"], "Unavailable")
})

test("alarm counts, fleet priority, anomaly and pre-replay metrics keep their respective sources", () => {
  const alarms = answer("Which alarms occur most frequently?")
  assert.deepEqual(alarms.evidence[0].rows[0], ["A_066", "3", "09:01:00.928 SGT"])
  const fleet = answer("How does this machine compare with the other machines?")
  assert.deepEqual(fleet.evidence[0].rows[0].slice(0, 3), ["s_4", "Production", "93.27%"])
  assert.equal(fleet.evidence[0].rows.length, 5)
  assert.match(words(answer("Is it behaving unusually?")), /0\.464077.+0\.545609/)
  assert.match(words(answer("How well did the model perform?")), /82\.74% fleet precision and 94\.81% fleet recall in the pre-replay/)
})

test("equipment meanings and unsupported questions return an explicit unknown", () => {
  const unknown = answer("What does A_028 mean? What is the root cause?")
  assert.ok(unknown.findings.some(row => row.kind === "Unknown" && row.text.includes("verified equipment documentation")))
  assert.equal(answer("What's for lunch?").findings[0].kind, "Unknown")
})

const completed = (output, input_tokens = 120, output_tokens = 20) => ({ status: "completed", output, usage: { input_tokens, output_tokens } })
const tool = (name, call_id, args = "{}") => ({ type: "function_call", name, call_id, arguments: args })
const selection = ids => completed([{ type: "message", content: [{ type: "output_text", text: JSON.stringify({ finding_ids: ids }) }] }])

test("simulated live AI calls tools and can only select retrieved finding IDs", async () => {
  const ctx = context("Which events explain the risk?")
  const requests = []
  const reply = await runAgent(ctx, async request => {
    requests.push(request)
    return requests.length === 1
      ? completed([tool("forecast_retrieval", "call_1"), tool("event_investigation", "call_2")])
      : selection(["event_investigation.1", "forecast_retrieval.1"])
  }, AbortSignal.timeout(1000))
  assert.equal(requests.length, 2)
  assert.equal(requests[0].store, false)
  assert.equal(requests[0].tool_choice, "required")
  assert.equal(requests[1].tool_choice, "none")
  assert.deepEqual(requests[1].input.filter(row => row.type === "function_call_output").map(row => row.call_id), ["call_1", "call_2"])
  assert.equal(reply.mode, "live_ai")
  assert.deepEqual(reply.findings.map(row => row.evidence_id), ["event_investigation", "forecast_retrieval"])
  assert.match(words(reply), /122,415[\s\S]+79\.47%/)
  assert.deepEqual(reply.usage, { api_requests: 2, input_tokens: 240, output_tokens: 40 })
})

test("the live agent rejects unknown tools, context overrides, repeated calls and unsupported findings", async () => {
  const ctx = context("What is the machine status?")
  for (const [output, message] of [
    [[tool("unsupported_tool", "a")], /Unexpected AI tool call/],
    [[tool("machine_status", "a", '{"at_ms":2000000000000}')], /context is fixed/],
    [[tool("machine_status", "a"), tool("machine_status", "b")], /Repeated tool call/],
    [Object.keys(tools).slice(0, 5).map((name, index) => tool(name, String(index))), /bounded tool plan/],
  ]) {
    await assert.rejects(runAgent(ctx, async () => completed(output), AbortSignal.timeout(1000)), message)
  }
  let calls = 0
  await assert.rejects(runAgent(ctx, async () => ++calls === 1 ? completed([tool("machine_status", "a")])
    : selection(["invented.1"]), AbortSignal.timeout(1000)), /no matching evidence/)
  await assert.rejects(runAgent(ctx, async () => ({ status: "incomplete", output: [] }), AbortSignal.timeout(1000)), /Incomplete AI response/)
})
