import { DAY_MS } from "./replay-clock.ts"

const replayDate = new Intl.DateTimeFormat("en-GB", {
  timeZone: "UTC", weekday: "long", day: "numeric", month: "short", year: "numeric",
})

// Store the browser's calendar date at UTC midnight so day offsets span calendar days even across DST.
export function browserCalendarDate(now: Date) {
  const date = new Date(0)
  date.setUTCFullYear(now.getFullYear(), now.getMonth(), now.getDate())
  return date.getTime()
}

export function formatReplayDate(dayOneDate: number, replayDay: number) {
  return replayDate.format(dayOneDate + (replayDay - 1) * DAY_MS)
}

// Copilot's saved evidence uses replay-day references. Translate them for display in the browser.
export function formatReplayDayMentions(text: string, formatDay: (day: number) => string) {
  return text.replace(/\bDay (10|[1-9])\b/g, (_, day: string) => formatDay(Number(day)))
}
