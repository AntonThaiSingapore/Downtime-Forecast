import assert from "node:assert/strict"
import test from "node:test"

const origin = new URL(process.env.COPILOT_TEST_URL ?? "http://127.0.0.1:3119").origin
const example = {
  equipment_id: "s_1", at_ms: Date.parse("2021-12-01T10:16:01+08:00"),
  horizon_minutes: 120, question: "Verify CSV line 122415",
}

function ask(body = example, sender = origin) {
  return fetch(`${origin}/api/copilot`, {
    method: "POST", headers: { "Content-Type": "application/json", Origin: sender },
    body: JSON.stringify(body), signal: AbortSignal.timeout(5000),
  })
}

test("same-origin browser questions return a timestamped answer without caching", async () => {
  const response = await ask()
  assert.equal(response.status, 200)
  assert.match(response.headers.get("cache-control"), /no-store/)
  const answer = await response.json()
  assert.equal(answer.mode, "deterministic")
  assert.equal(answer.context.clock.at_ms, example.at_ms)
  assert.match(answer.findings[0].text, /122,415.+A_028/)
  const readings = Object.fromEntries(answer.evidence[0].rows)
  assert.equal(readings["Reading status"], "Open")
  assert.equal(readings.po, "Unavailable")
})

test("the source row first appears at its start and reveals its counter at closure", async () => {
  const times = ["10:15:58.417", "10:15:58.418", "10:16:02.318"]
  const answers = await Promise.all(times.map(async time => {
    const response = await ask({ ...example, at_ms: Date.parse(`2021-12-01T${time}+08:00`) })
    assert.equal(response.status, 200)
    return response.json()
  }))
  assert.equal(answers[0].evidence[0].rows.length, 0)
  assert.equal(Object.fromEntries(answers[1].evidence[0].rows).po, "Unavailable")
  assert.equal(Object.fromEntries(answers[2].evidence[0].rows).po, "97,200,988")
})

test("the API validates the request sender, payload size and replay bounds", async () => {
  const checks = [
    [example, 403, "http://another-origin.invalid"],
    [{ question: "x".repeat(5000) }, 413],
    [{ ...example, at_ms: Date.parse("2021-12-11T00:00:00+08:00") }, 400],
    [{ ...example, equipment_id: "s_6" }, 400],
    [{ ...example, horizon_minutes: 180 }, 400],
  ]
  await Promise.all(checks.map(async ([body, status, sender]) => assert.equal((await ask(body, sender)).status, status)))
})
