import assert from "node:assert/strict"
import { readFileSync } from "node:fs"
import { after, test } from "node:test"
import { chromium } from "playwright-core"
import { jumpTime } from "../lib/replay-clock.ts"

const origin = new URL(process.env.DOWNTIME_TEST_URL ?? "http://127.0.0.1:3119").origin
const manifest = JSON.parse(readFileSync(new URL("../data/replay/stage_10_manifest.json", import.meta.url)))
const reference = JSON.parse(readFileSync(new URL("./fixtures/stage_12_replay_expectations.json", import.meta.url)))
const samples = new Map(reference.samples.map(sample => [sample.name, sample]))
const sample = samples.get("open_stop")
const risk = (horizon, frame = sample) => frame.machines.s_1.forecasts[horizon]
const percent = value => `${(100 * value).toFixed(2)}%`
const sameProbability = (actual, expected) => assert.ok(Math.abs(actual - expected) < 1e-12, `${actual} vs ${expected}`)
const dates = ["Thursday, 24 Dec 2026", "Friday, 25 Dec 2026", "Saturday, 26 Dec 2026", "Sunday, 27 Dec 2026", "Monday, 28 Dec 2026",
  "Tuesday, 29 Dec 2026", "Wednesday, 30 Dec 2026", "Thursday, 31 Dec 2026", "Friday, 1 Jan 2027", "Saturday, 2 Jan 2027"]
const dateClock = (day, time) => `${dates[day - 1]} · ${time} SGT`
const dayOne = dateClock(1, "10:16:01")
const now = new Date("2026-12-24T02:16:01Z")

async function request(path, options) {
  return fetch(`${origin}${path}`, { signal: AbortSignal.timeout(8000), ...options })
}

async function replay(at) {
  const response = await request(`/api/replay?at=${at}`)
  assert.equal(response.status, 200)
  assert.match(response.headers.get("cache-control"), /no-store/)
  return response.json()
}

async function copilot(question, options) {
  const response = await request("/api/copilot", {
    method: "POST", headers: { "Content-Type": "application/json", Origin: origin },
    body: JSON.stringify({ question, at_ms: sample.at_ms, equipment_id: "s_1", horizon_minutes: 120, ...options }),
  })
  assert.equal(response.status, 200)
  return response.json()
}

test("the replay API agrees with 100 DuckDB machine snapshots across all ten days", async () => {
  assert.equal(reference.archive_sha256, manifest.archive_sha256)
  assert.equal(reference.samples.length, 20)
  for (const expected of reference.samples) {
    const actual = await replay(expected.at_ms)
    assert.equal(actual.clock.at_ms, expected.at_ms, expected.name)
    assert.equal(actual.clock.day, 1 + Math.floor((expected.at_ms - manifest.start_ms) / 86_400_000))
    assert.equal(actual.clock.timezone, "Asia/Singapore")
    assert.deepEqual(actual.machines.map(item => item.equipment_id), manifest.machine_ids)
    for (const machine of actual.machines) {
      const target = expected.machines[machine.equipment_id]
      assert.deepEqual(machine.state, { state: target.state, logged_alarm: target.logged_alarm, state_start_ms: target.state_start_ms })
      assert.equal(machine.events[0].csv_line, target.csv_line)
      assert.equal(machine.events[0].observed_end_ms, expected.at_ms)
      assert.equal(machine.events[0].closed, false)
      for (const event of machine.events) {
        assert.ok(event.start_ms <= event.observed_end_ms && event.observed_end_ms <= expected.at_ms)
        if (!event.closed) assert.deepEqual([event.pi, event.po, event.reported_speed, event.output_delta], [null, null, null, null])
      }
      for (const horizon of [60, 120]) {
        const { origin_ms, trigger_type, probability, threshold, alert, reference_probability } = target.forecasts[horizon]
        const seen = machine.forecasts[horizon]
        assert.deepEqual([seen.origin_ms, seen.trigger_type, seen.alert], [origin_ms, trigger_type, alert])
        sameProbability(seen.probability, probability)
        sameProbability(seen.threshold, threshold)
        sameProbability(seen.reference_probability, reference_probability)
        const shap = [...manifest.features, "equipment_id"].reduce((sum, key) => sum + (seen[`shap_${key}`] ?? 0), seen.reference_probability)
        sameProbability(shap, seen.probability)
      }
      if (target.recent_disruption_ms != null) sameProbability(machine.recent_disruption_seconds_60m, target.recent_disruption_ms / 1000)
      assert.ok(machine.risk_history.every(row => row.origin_ms <= expected.at_ms))
      assert.equal(machine.retrospective.length, target.mature_outcomes)
      assert.ok(machine.retrospective.every(row => row.window_end_ms <= expected.at_ms))
    }
  }
})

test("the Copilot and replay match risk, history and source row availability at the same instant", async () => {
  const [frame, answer, history, closed, future] = await Promise.all([
    replay(sample.at_ms), copilot("What is the next hour forecast probability?"),
    copilot("How much downtime was recorded in the last hour?"),
    copilot("Verify CSV line 122415", { at_ms: samples.get("closed_stop").at_ms }),
    copilot("Verify CSV line 122415", { at_ms: samples.get("before_stop").at_ms }),
  ])
  assert.equal(answer.context.clock.at_ms, frame.clock.at_ms)
  assert.equal(answer.context.horizon_minutes, 60)
  assert.match(answer.findings[0].text, new RegExp(percent(risk(60).probability).replace(".", "\\.")))
  assert.equal(answer.evidence[0].href, "/forecasts/s_1?horizon=60")
  assert.equal(answer.mode, "deterministic")
  assert.equal(Object.fromEntries(history.evidence[0].rows)["Combined disruption"], `${frame.machines[0].recent_disruption_seconds_60m.toFixed(3)} s`)
  assert.equal(Object.fromEntries(closed.evidence[0].rows).po, "97,200,988")
  assert.equal(future.evidence[0].rows.length, 0)
})

test("the production routes, invalid machine, and private archive path respond as expected", async () => {
  const publicPages = ["overview", "downtime-risk", "investigation", "forecasts", "explainability", "copilot", "validation", "methodology"]
  const machines = ["investigation", "forecasts", "explainability"].flatMap(section => manifest.machine_ids.map(machine => `${section}/${machine}`))
  for (const path of [...publicPages, ...machines]) {
    const response = await request(`/${path}`)
    assert.equal(response.status, 200, path)
    await response.text()
  }
  for (const path of ["/investigation/s_99", "/data/replay/stage_10_replay_v1.json.gz"]) {
    const response = await request(path)
    assert.equal(response.status, 404, path)
    await response.text()
  }
  for (const at of [manifest.start_ms - 1, manifest.end_ms]) {
    assert.equal((await request(`/api/replay?at=${at}`)).status, 400)
  }
})

test("both production API traces package the archive without test dependencies", () => {
  const archive = new URL("../data/replay/stage_10_replay_v1.json.gz", import.meta.url).href
  for (const route of ["replay", "copilot"]) {
    const traceUrl = new URL(`../.next/server/app/api/${route}/route.js.nft.json`, import.meta.url)
    const trace = JSON.parse(readFileSync(traceUrl))
    const paths = trace.files.map(file => new URL(file, traceUrl).href)
    assert.ok(paths.includes(archive), `${route} is missing its replay archive`)
    assert.ok(paths.every(path => !path.includes("/playwright-core/") && !path.endsWith("stage_12_replay_expectations.json")))
  }
})

let browser
after(async () => browser?.close())

async function visitor(options) {
  browser ??= await chromium.launch()
  const context = await browser.newContext({ timezoneId: "Asia/Singapore", ...options })
  const page = await context.newPage()
  page.setDefaultTimeout(8000)
  const errors = []
  page.on("pageerror", error => errors.push(error.message))
  return { context, page, errors }
}

const button = (page, name) => page.getByRole("button", { name, exact: true })
const link = (page, name) => page.getByRole("link", { name, exact: true })
const clock = page => page.getByTestId("replay-clock")
const clockText = (page, text) => clock(page).filter({ hasText: text })
const datePicker = page => page.getByLabel("Replay date")
const timeTrigger = page => page.getByRole("button", { name: /^Jump time \(SGT\)/ })
const timeInput = page => page.getByRole("textbox", { name: "24-hour time (SGT)", exact: true })

async function freezeClock(page, time = now) {
  await page.clock.install({ time: new Date(time.getTime() - 60_000) })
  await page.clock.pauseAt(time)
}

async function setJumpTime(page, time) {
  await timeTrigger(page).click()
  await timeInput(page).fill(time)
  await button(page, "Set time").click()
}

async function waitForJump(page, day, time, date = dates[day - 1]) {
  await clockText(page, `${date} · ${time} SGT`).waitFor()
  await button(page, "Pause").and(page.locator(":enabled")).waitFor()
}

async function jump(page, day, time) {
  await datePicker(page).selectOption(String(day))
  await setJumpTime(page, time)
  await button(page, "Jump").click()
  await waitForJump(page, day, time)
}

test("dates come from the browser after hydration and update at browser-local midnight", { timeout: 45000 }, async () => {
  const html = await (await request("/downtime-risk")).text()
  assert.match(html, /<time data-testid="replay-clock">Singapore time<\/time>/)
  const { context, page, errors } = await visitor({ locale: "en-US", timezoneId: "America/Los_Angeles" })
  try {
    await freezeClock(page)
    await page.goto(`${origin}/downtime-risk`)
    await clockText(page, "Wednesday, 23 Dec 2026 · 10:16:01 SGT").waitFor()
    const labels = await datePicker(page).locator("option").allTextContents()
    assert.deepEqual(labels, ["Wednesday, 23 Dec 2026", ...dates.slice(0, 9)])
    await datePicker(page).selectOption("2")
    await button(page, "Jump").click()
    await waitForJump(page, 2, "10:16:01", "Thursday, 24 Dec 2026")
    await button(page, "Pause").click()

    await page.clock.setSystemTime(new Date("2026-12-24T08:00:00Z"))
    await page.clock.runFor(500)
    await clockText(page, "Friday, 25 Dec 2026 · 10:16:01 SGT").waitFor()
    assert.equal(await datePicker(page).inputValue(), "2")

    await page.clock.setSystemTime(new Date("2028-02-29T08:00:00Z"))
    await page.clock.runFor(500)
    await clockText(page, "Wednesday, 1 Mar 2028 · 10:16:01 SGT").waitFor()
    assert.equal(await datePicker(page).locator("option").first().textContent(), "Tuesday, 29 Feb 2028")
    assert.deepEqual(errors, [])
  } finally {
    await context.close()
  }
})

test("changing day captures the displayed time and Jump continues at the selected speed", { timeout: 45000 }, async () => {
  const { context, page, errors } = await visitor()
  try {
    await freezeClock(page, new Date("2026-12-24T06:25:30Z"))
    await page.goto(`${origin}/downtime-risk`)
    await clockText(page, dateClock(1, "14:25:30")).waitFor()
    await button(page, "10×").click()
    await datePicker(page).selectOption("4")
    assert.equal(await timeTrigger(page).innerText(), "14:25:30")

    await page.clock.runFor(500)
    await clockText(page, dateClock(1, "14:25:35")).waitFor()
    assert.equal(await timeTrigger(page).innerText(), "14:25:30")
    await button(page, "Pause").click()
    await button(page, "Jump").click()
    await waitForJump(page, 4, "14:25:30")
    assert.equal(await button(page, "10×").getAttribute("aria-pressed"), "true")

    await page.clock.runFor(500)
    await clockText(page, dateClock(4, "14:25:35")).waitFor()
    assert.deepEqual(errors, [])
  } finally {
    await context.close()
  }
})

test("the time dropdown accepts explicit 24-hour times in an AM/PM browser locale", { timeout: 45000 }, async () => {
  const { context, page, errors } = await visitor({ locale: "en-US", timezoneId: "America/Los_Angeles" })
  try {
    await freezeClock(page, new Date("2026-12-24T06:25:30Z"))
    await page.goto(`${origin}/downtime-risk`)
    await clockText(page, "Wednesday, 23 Dec 2026 · 14:25:30 SGT").waitFor()
    const trigger = timeTrigger(page)
    assert.equal(await trigger.getAttribute("aria-expanded"), "false")
    assert.equal(await trigger.locator("svg").count(), 1)
    await trigger.press("Enter")
    await page.getByRole("dialog", { name: "24-hour time (SGT)" }).waitFor()
    assert.equal(await trigger.getAttribute("aria-expanded"), "true")
    assert.ok(await timeInput(page).evaluate(element => element === document.activeElement))
    assert.equal(await timeInput(page).inputValue(), "14:25:30")

    await timeInput(page).fill("02:25 PM")
    await timeInput(page).press("Enter")
    assert.equal(await timeInput(page).getAttribute("aria-invalid"), "true")
    await page.getByRole("alert").filter({ hasText: "Enter a time between" }).waitFor()
    await timeInput(page).press("Escape")
    assert.equal(await trigger.getAttribute("aria-expanded"), "false")
    assert.ok(await trigger.evaluate(element => element === document.activeElement))

    await trigger.click()
    await page.getByLabel("Hour", { exact: true }).selectOption("21")
    await page.getByLabel("Minute", { exact: true }).selectOption("7")
    await page.getByLabel("Second", { exact: true }).selectOption("5")
    await button(page, "Set time").click()
    assert.equal(await trigger.innerText(), "21:07:05")
    await datePicker(page).selectOption("7")
    await button(page, "Jump").click()
    await waitForJump(page, 7, "21:07:05", "Tuesday, 29 Dec 2026")

    await trigger.press("ArrowDown")
    await timeInput(page).fill("23:59")
    await timeInput(page).press("Enter")
    assert.equal(await trigger.innerText(), "23:59:00")
    assert.equal(await clock(page).innerText(), "Tuesday, 29 Dec 2026 · 21:07:05 SGT")
    assert.deepEqual(errors, [])
  } finally {
    await context.close()
  }
})

test("retrying a failed jump starts playback at the original target", { timeout: 45000 }, async () => {
  const { context, page } = await visitor()
  try {
    await freezeClock(page)
    await page.goto(`${origin}/downtime-risk`)
    await button(page, "Pause").click()
    await button(page, "60×").click()
    const at = jumpTime(manifest, 6, "12:34:56")
    await page.route(url => url.pathname === "/api/replay" && url.searchParams.get("at") === String(at),
      route => route.fulfill({ status: 503 }), { times: 1 })
    await datePicker(page).selectOption("6")
    await setJumpTime(page, "12:34:56")
    await button(page, "Jump").click()
    await page.getByRole("alert").filter({ hasText: "Replay data could not be loaded" }).waitFor()
    await button(page, "Retry").click()
    await waitForJump(page, 6, "12:34:56")
    await page.clock.runFor(500)
    await clockText(page, dateClock(6, "12:35:26")).waitFor()
  } finally {
    await context.close()
  }
})

test("desktop: fleet, Copilot, forecast, explanation and source drill-down carry the answer time and horizon", { timeout: 45000 }, async () => {
  const { context, page, errors } = await visitor({ viewport: { width: 1440, height: 950 } })
  try {
    await freezeClock(page)
    await page.goto(`${origin}/downtime-risk`)
    await button(page, "Pause").click()
    await jump(page, 1, "10:16:01")
    await button(page, "s_1").click()
    await page.locator(".current-risk strong").filter({ hasText: percent(risk(120).probability) }).waitFor()
    await button(page, "Next 1 hour").click()
    await page.locator(".current-risk strong").filter({ hasText: percent(risk(60).probability) }).waitFor()
    await link(page, "Ask Copilot").click()
    await page.getByRole("heading", { name: "Industrial AI Copilot", exact: true }).waitFor()
    assert.equal(await page.getByLabel("Machine", { exact: true }).inputValue(), "s_1")
    assert.equal(await button(page, "Next 1 hour").getAttribute("aria-pressed"), "true")
    await button(page, "Why did the forecast probability change?").click()
    const answer = page.getByRole("region", { name: "Copilot answer" })
    await answer.getByRole("heading", { name: "Why did the forecast probability change?" }).waitFor()
    assert.match(await answer.innerText(), /Thursday, 24 Dec 2026 · 10:16:01\.000 SGT · s_1 · 60-minute forecast/)
    await button(page, "Pause").click()
    await page.clock.setSystemTime(new Date("2026-12-24T02:17:10Z"))
    await button(page, "Run").click()
    await clockText(page, dateClock(1, "10:17:10")).waitFor()
    assert.match(await answer.innerText(), /10:16:01\.000 SGT/)
    await link(page, "Forecast retrieval").first().click()
    await page.locator("#evidence-forecast_retrieval").getByRole("link", { name: "Open dashboard evidence" }).click()
    await page.getByRole("heading", { name: "Downtime forecasts · s_1", exact: true }).waitFor()
    await clockText(page, dayOne).waitFor()
    assert.equal(await button(page, "Next 1 hour").getAttribute("aria-pressed"), "true")
    assert.equal(await page.locator(".ticket-risk strong").innerText(), percent(risk(60).probability))
    await link(page, "Explain probability").click()
    await page.getByRole("heading", { name: "Explainable AI · s_1", exact: true }).waitFor()
    assert.equal(await button(page, "Next 1 hour").getAttribute("aria-pressed"), "true")
    assert.ok((await page.locator(".explanation-endpoints").innerText()).includes(percent(risk(60).probability)))
    await link(page, "Inspect recorded evidence").click()
    await page.getByRole("heading", { name: "Machine investigation · s_1", exact: true }).waitFor()
    const newest = page.locator(".event-list details").first()
    await newest.locator("summary").click()
    assert.match(await newest.innerText(), /122,415/)
    assert.match(await newest.innerText(), /10:16:01\.000 · open/)
    await link(page, "View forecasts").click()
    await button(page, "Retrospective outcomes").click()
    await jump(page, 1, "11:14:59")
    assert.equal(await page.getByText("10:15:00.000", { exact: true }).count(), 0)
    await jump(page, 1, "11:15:00")
    await page.getByRole("row").filter({ hasText: "10:15:00.000" }).waitFor()
    await button(page, "Next 2 hours").click()
    await jump(page, 1, "12:14:59")
    assert.equal(await page.getByText("10:15:00.000", { exact: true }).count(), 0)
    await jump(page, 1, "12:15:00")
    await page.getByRole("row").filter({ hasText: "10:15:00.000" }).waitFor()
    await jump(page, 1, "23:45:00")
    await page.getByText("Friday, 25 Dec 2026 · 01:45 SGT", { exact: true }).waitFor()
    assert.deepEqual(errors, [])
  } finally {
    await context.close()
  }
})

test("browser: a newer jump supersedes a pending frame and a second visitor has an independent clock", { timeout: 45000 }, async () => {
  const first = await visitor()
  const second = await visitor()
  let release
  try {
    await Promise.all([first.page, second.page].map(async page => {
      await freezeClock(page)
      await page.goto(`${origin}/downtime-risk`)
      await button(page, "Pause").click()
    }))
    await jump(second.page, 4, "11:00:00")
    const at = manifest.start_ms + 6 * 86_400_000 + (12 * 60 * 60 + 34 * 60 + 56) * 1000
    let arrived, finished
    const held = new Promise(resolve => { release = resolve })
    const started = new Promise(resolve => { arrived = resolve })
    const settled = new Promise(resolve => { finished = resolve })
    const page = first.page
    await page.route(url => url.pathname === "/api/replay" && url.searchParams.get("at") === String(at), async route => {
      arrived()
      await held
      await route.continue().catch(() => {})
      finished()
    })
    await datePicker(page).selectOption("7")
    await setJumpTime(page, "12:34:56")
    await button(page, "Jump").click()
    await started
    await jump(page, 2, "09:00:00")
    release()
    await settled
    assert.equal(await clock(page).innerText(), dateClock(2, "09:00:00"))
    assert.equal(await clock(second.page).innerText(), dateClock(4, "11:00:00"))
    assert.deepEqual([...first.errors, ...second.errors], [])
  } finally {
    release?.()
    await Promise.all([first.context.close(), second.context.close()])
  }
})

test("mobile: controls fit, a six-hour answer opens, and fast playback stops at the final tick", { timeout: 45000 }, async () => {
  const { context, page, errors } = await visitor({ viewport: { width: 390, height: 860 }, isMobile: true, hasTouch: true })
  try {
    await freezeClock(page)
    await page.goto(`${origin}/copilot`)
    await button(page, "Pause").click()
    await jump(page, 1, "10:16:01")
    await timeTrigger(page).click()
    const menu = await page.getByRole("dialog", { name: "24-hour time (SGT)" }).boundingBox()
    assert.ok(menu && menu.x >= 0 && menu.x + menu.width <= 390)
    await timeInput(page).press("Escape")
    const question = "How much performance loss occurred in the last six hours?"
    await button(page, question).click()
    const answer = page.getByRole("region", { name: "Copilot answer" })
    await answer.getByRole("heading", { name: question, exact: true }).waitFor()
    assert.match(await answer.innerText(), /3708\.434 s of performance loss/)
    await link(page, "Historical analysis").click()
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    for (const speed of ["1×", "10×", "60×", "600×"]) {
      await button(page, speed).click()
      assert.equal(await button(page, speed).getAttribute("aria-pressed"), "true")
    }
    await button(page, "Pause").click()
    await button(page, "Run").click()
    await button(page, "Pause").waitFor()
    await page.clock.fastForward(1_600_000)
    await page.getByText("Replay ended", { exact: true }).waitFor()
    assert.equal(await clock(page).innerText(), dateClock(10, "23:59:59"))
    assert.ok(await button(page, "Run").isEnabled())
    assert.deepEqual(errors, [])
  } finally {
    await context.close()
  }
})
