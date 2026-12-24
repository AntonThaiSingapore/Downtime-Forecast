"use client"

import { useState, type FormEvent } from "react"
import { Clock3, Pause, Play } from "lucide-react"
import { replayDayCount, jumpTime, speeds } from "@/lib/replay-clock"
import { formatReplayClock } from "@/lib/format"
import { useReplay } from "./replay-provider"
import { ReplayTimePicker } from "./replay-time-picker"
import { Segment } from "./ui"

const speedOptions = speeds.map(value => ({ value, label: `${value}×` }))

export function ReplayBar() {
  const { manifest, frame, playing, pending, error, speed, run, pause, jump, retry, changeSpeed, dateLabelsReady, formatDay } = useReplay()
  const [draft, setDraft] = useState<{ day: number; time: string; timeEdited: boolean } | null>(null)
  const [jumpError, setJumpError] = useState("")
  const clock = frame?.clock
  const finished = clock?.at_ms === manifest.end_ms - 1
  const dayCount = replayDayCount(manifest)
  const displayedTime = clock ? formatReplayClock(clock.at_ms) : "00:00:00"
  const chosen = draft ?? { day: clock?.day ?? 1, time: displayedTime, timeEdited: false }

  function submitJump(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const at = jumpTime(manifest, chosen.day, chosen.time)
    if (at == null) {
      setJumpError("Choose a date and a valid Singapore time.")
      return
    }
    setJumpError("")
    setDraft(null)
    jump(at)
  }

  function runFromBrowserTime() {
    setJumpError("")
    setDraft(null)
    run()
  }

  return <section className="replay-bar" aria-label="Playback controls">
    <div className="replay-bar__row">
      <div className="replay-clock">
        <Clock3 size={19} aria-hidden />
        <time data-testid="replay-clock">{clock && dateLabelsReady ? `${formatDay(clock.day)} · ${displayedTime} SGT` : "Singapore time"}</time>
      </div>
      <div className="replay-play">
        {finished && !pending && !error ? <span className="pill state-idle" role="status">Replay ended</span> : null}
        <button type="button" className="button primary" onClick={playing ? pause : runFromBrowserTime}
          disabled={pending || Boolean(error) || !clock}>
          {playing ? <Pause size={15} aria-hidden /> : <Play size={15} aria-hidden />}
          {playing ? "Pause" : "Run"}
        </button>
        <Segment value={speed} onChange={changeSpeed} options={speedOptions} label="Playback speed" />
      </div>
      <form className="replay-jump" onSubmit={submitJump}>
        <label className="sr-only" htmlFor="replay-day">Replay date</label>
        <select id="replay-day" value={chosen.day} disabled={!dateLabelsReady} onChange={event => {
          setDraft({ ...chosen, day: Number(event.target.value), time: chosen.timeEdited ? chosen.time : displayedTime })
        }}>
          {dateLabelsReady ? Array.from({ length: dayCount }, (_, index) =>
            <option key={index + 1} value={index + 1}>{formatDay(index + 1)}</option>) : <option value={1}>Date</option>}
        </select>
        <ReplayTimePicker value={chosen.time} onChange={time => setDraft({ ...chosen, time, timeEdited: true })} />
        <button type="submit" className="button secondary">Jump</button>
      </form>
    </div>
    {error ? <div className="replay-message" role="alert">{error}
      <button type="button" className="button secondary" onClick={retry}>Retry</button>
    </div> : null}
    {jumpError ? <p className="replay-message" role="alert">{jumpError}</p> : null}
  </section>
}
