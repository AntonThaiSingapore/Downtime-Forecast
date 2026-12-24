import assert from "node:assert/strict"
import { createHash } from "node:crypto"
import { readFileSync } from "node:fs"
import test from "node:test"
import { gunzipSync } from "node:zlib"
import { advanceReplay, currentTimeOnDayOne, formatTimeOfDay, jumpTime, parseReplayTime, replayDay, replayDayCount, speeds } from "../lib/replay-clock.ts"
import { formatReplayClock } from "../lib/format.ts"
import { browserCalendarDate, formatReplayDate, formatReplayDayMentions } from "../lib/replay-calendar.ts"
import { replayFrame, upperBound } from "../lib/replay-view.ts"

const file = name => new URL(`../data/${name}`, import.meta.url)
const manifest = JSON.parse(readFileSync(file("replay/stage_10_manifest.json"), "utf-8"))
const compressed = readFileSync(file("replay/stage_10_replay_v1.json.gz"))
const archive = JSON.parse(gunzipSync(compressed).toString("utf-8"))
const atDayOne = time => jumpTime(manifest, 1, time)
const frame = at => replayFrame(archive, manifest, at)
const first = at => frame(at).machines[0]

test("the archive matches the published digest and covers all machines and days", () => {
  assert.equal(createHash("sha256").update(compressed).digest("hex"), manifest.archive_sha256)
  assert.deepEqual(archive.machines.map(machine => machine.equipment_id), manifest.machine_ids)
  assert.equal(replayDayCount(manifest), 10)
  assert.equal(archive.machines.reduce((n, machine) => n + machine.forecasts.length, 0), 13587)
})

test("the current Singapore time maps to Day 1, including midnight", () => {
  assert.equal(currentTimeOnDayOne(manifest, Date.UTC(2026, 11, 23, 2, 15, 17, 123)), atDayOne("10:15:17") + 123)
  assert.equal(currentTimeOnDayOne(manifest, Date.UTC(2026, 11, 23, 16)), manifest.start_ms)
})

test("replay dates advance across month, year and leap-year boundaries", () => {
  const december = browserCalendarDate(new Date(2026, 11, 24, 23, 59))
  assert.equal(formatReplayDate(december, 1), "Thursday, 24 Dec 2026")
  assert.equal(formatReplayDate(december, 2), "Friday, 25 Dec 2026")
  assert.equal(formatReplayDate(december, 9), "Friday, 1 Jan 2027")

  const leap = browserCalendarDate(new Date(2024, 1, 28, 12))
  assert.equal(formatReplayDate(leap, 2), "Thursday, 29 Feb 2024")
  assert.equal(formatReplayDate(leap, 3), "Friday, 1 Mar 2024")
  const common = browserCalendarDate(new Date(2025, 1, 28, 12))
  assert.equal(formatReplayDate(common, 2), "Saturday, 1 Mar 2025")
})

test("browser display dates translate evidence day references without changing measurements", () => {
  const today = browserCalendarDate(new Date(2026, 11, 24))
  const display = text => formatReplayDayMentions(text, day => formatReplayDate(today, day))
  assert.equal(display("Day 1–Day 10"), "Thursday, 24 Dec 2026–Saturday, 2 Jan 2027")
  assert.equal(display("Before Day 1 · 23:52:00 SGT"), "Before Thursday, 24 Dec 2026 · 23:52:00 SGT")
  assert.equal(display("57.35% from line 122,415"), "57.35% from line 122,415")
})

test("elapsed real time scales with speed and clips on the last millisecond of Day 10", () => {
  for (const factor of speeds) {
    assert.equal(advanceReplay(manifest, manifest.start_ms, 1234, factor), manifest.start_ms + 1234 * factor)
  }
  assert.equal(advanceReplay(manifest, manifest.end_ms - 1000, 2000, 600), manifest.end_ms - 1)
  assert.equal(replayDay(manifest, manifest.end_ms - 1), 10)
  assert.equal(jumpTime(manifest, 10, "23:59:59"), manifest.end_ms - 1000)
  assert.equal(jumpTime(manifest, 11, "00:00:00"), null)
  assert.equal(jumpTime(manifest, 1, "24:00:00"), null)
})

test("a jump uses the displayed 24-hour time on the selected Singapore day", () => {
  const current = Date.parse("2021-12-01T14:25:30+08:00")
  const clock = formatReplayClock(current)
  assert.equal(clock, "14:25:30")
  assert.equal(jumpTime(manifest, 4, clock), Date.parse("2021-12-04T14:25:30+08:00"))
  assert.equal(jumpTime(manifest, 4, "03:20:15"), Date.parse("2021-12-04T03:20:15+08:00"))
  assert.equal(formatReplayClock(manifest.start_ms), "00:00:00")
  assert.equal(formatReplayClock(manifest.end_ms - 1), "23:59:59")
})

test("the time selector normalizes valid input and rejects AM/PM and out-of-range parts", () => {
  assert.equal(formatTimeOfDay(parseReplayTime("03:20")), "03:20:00")
  assert.equal(formatTimeOfDay(parseReplayTime("23:59:59")), "23:59:59")
  for (const input of ["2:25", "02:25 PM", "02:25:30 AM", "24:00", "12:60", "12:30:60", "23:59\n"]) {
    assert.equal(parseReplayTime(input), null, input)
    assert.equal(jumpTime(manifest, 1, input), null, input)
  }
})

test("lookup includes entries at the exact requested timestamp", () => {
  const times = [4, 8, 8, 20]
  assert.equal(upperBound(times, 3, value => value), 0)
  assert.equal(upperBound(times, 7, value => value), 1)
  assert.equal(upperBound(times, 8, value => value), 3)
})

test("the replay reproduces the verified dashboard snapshot for every machine", () => {
  const snapshot = JSON.parse(readFileSync(file("stage_09_snapshot.json"), "utf-8"))
  const actual = frame(snapshot.clock.at_ms)
  assert.deepEqual(actual.clock, snapshot.clock)
  for (const [index, saved] of snapshot.machines.entries()) {
    const machine = actual.machines[index]
    for (const field of ["equipment_id", "state", "forecasts", "anomaly", "risk_history", "events", "transitions", "alarm_counts", "bins"]) {
      assert.deepEqual(machine[field], saved[field], `${machine.equipment_id} ${field}`)
    }
    assert.deepEqual(machine.retrospective.map(({ threshold, trigger_type, ...outcome }) => outcome), saved.retrospective)
  }
})

test("a new event updates state and forecasts at the recorded millisecond", () => {
  const change = atDayOne("10:15:58") + 418
  const before = first(change - 1), after = first(change)
  assert.equal(before.state.state, "production")
  assert.equal(after.state.state, "downtime")
  assert.equal(after.state.state_start_ms, change)
  assert.equal(after.forecasts[120].origin_ms, change)
  assert.equal(after.forecasts[120].trigger_type, "event")
  assert.equal((100 * after.forecasts[120].probability).toFixed(2), "79.47")
  assert.equal((100 * before.forecasts[120].probability).toFixed(2), "71.37")
  assert.equal(after.events[0].csv_line, 122415)
  assert.equal(after.events[0].closed, false)
  assert.equal(after.events[0].reported_speed, null)
  assert.equal(after.events[0].observed_end_ms, change)
  assert.equal(after.events[1].closed, true)
  const ongoing = first(change + 1000)
  assert.equal(ongoing.state.state_start_ms, change)
  assert.equal(ongoing.forecasts[120].origin_ms, change)
  assert.ok(Math.abs(ongoing.recent_disruption_seconds_60m - after.recent_disruption_seconds_60m - 1) < 1e-9)
})

test("actual outcomes appear only at the end of their forecast window", () => {
  const origin = atDayOne("10:15:00")
  const mature = atDayOne("11:15:00")
  const match = row => row.origin_ms === origin && row.horizon_minutes === 60
  assert.equal(first(mature - 1).retrospective.some(match), false)
  assert.equal(first(mature).retrospective.find(match).target, 1)
})

test("an uncovered state remains unknown and clears the current alert and anomaly", () => {
  const unavailable = { ...archive, machines: [{ ...archive.machines[0], intervals: [] }] }
  const opaque = replayFrame(unavailable, manifest, atDayOne("10:15:00")).machines[0]
  assert.equal(opaque.state, null)
  assert.deepEqual(opaque.forecasts, {})
  assert.equal(opaque.anomaly, null)
  assert.equal(opaque.recent_disruption_seconds_60m, null)
  assert.ok(opaque.bins.every(row => row.downtime_seconds == null))
})
