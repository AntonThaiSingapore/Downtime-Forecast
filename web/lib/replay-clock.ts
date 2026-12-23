import type { ReplayManifest } from "./replay-types"

export const DAY_MS = 86_400_000
export const speeds = [1, 10, 60, 600] as const
export type Speed = typeof speeds[number]

export function replayDayCount(range: ReplayManifest) {
  return Math.round((range.end_ms - range.start_ms) / DAY_MS)
}

export function currentTimeOnDayOne(range: ReplayManifest, now: number) {
  const timeOfDay = ((now + range.offset_ms) % DAY_MS + DAY_MS) % DAY_MS
  return range.start_ms + timeOfDay
}

export function replayDay(range: ReplayManifest, at: number) {
  return 1 + Math.floor((at - range.start_ms) / DAY_MS)
}

export function advanceReplay(range: ReplayManifest, origin: number, elapsed: number, speed: Speed) {
  return Math.min(range.end_ms - 1, origin + Math.floor(Math.max(0, elapsed) * speed))
}

export function jumpTime(range: ReplayManifest, day: number, clock: string) {
  const match = /^(\d{2}):(\d{2})(?::(\d{2}))?$/.exec(clock)
  if (!Number.isInteger(day) || day < 1 || day > replayDayCount(range) || !match) return null
  const hour = Number(match[1]), minute = Number(match[2]), second = Number(match[3] ?? "0")
  if (hour > 23 || minute > 59 || second > 59) return null
  return range.start_ms + (day - 1) * DAY_MS + (hour * 3600 + minute * 60 + second) * 1000
}
