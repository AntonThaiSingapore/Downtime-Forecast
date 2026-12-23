"use client"

import { useState, type FormEvent } from "react"
import { Clock3, Pause, Play, RotateCcw } from "lucide-react"
import { replayDayCount, jumpTime, speeds } from "@/lib/replay-clock"
import { formatReplayClock } from "@/lib/format"
import { useReplay } from "./replay-provider"
import { Segment } from "./ui"

const speedOptions = speeds.map(value => ({ value, label: `${value}×` }))

export function ReplayBar() {
  const { manifest, frame, playing, pending, error, speed, play, pause, seek, retry, changeSpeed } = useReplay()
  const [draft, setDraft] = useState<{ day: number; time: string } | null>(null)
  const [jumpError, setJumpError] = useState("")
  const clock = frame?.clock
  const finished = clock?.at_ms === manifest.end_ms - 1
  const dayCount = replayDayCount(manifest)
  const chosen = draft ?? { day: clock?.day ?? 1, time: clock ? formatReplayClock(clock.at_ms) : "00:00:00" }
  const status = error ? "Unavailable" : pending ? "Loading" : finished ? "Replay ended" : playing ? "Playing" : "Paused"

  function jump(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const at = jumpTime(manifest, chosen.day, chosen.time)
    if (at == null) {
      setJumpError("Choose a day and a valid Singapore time.")
      return
    }
    setJumpError("")
    setDraft(null)
    seek(at)
  }

  function restart() {
    setJumpError("")
    setDraft(null)
    seek(manifest.start_ms)
  }

  return <section className="replay-bar" aria-label="Historical replay controls">
    <div className="replay-bar__row">
      <div className="replay-clock">
        <Clock3 size={19} aria-hidden />
        <div><strong>Historical replay</strong>
          <time data-testid="replay-clock">{clock ? `Day ${clock.day} · ${formatReplayClock(clock.at_ms)} SGT` : "Singapore time"}</time></div>
      </div>
      <div className="replay-play">
        <span className="pill state-idle replay-status" role="status">{status}</span>
        <button type="button" className="button primary" onClick={playing ? pause : play}
          disabled={pending || Boolean(error) || finished || !clock}>
          {playing ? <Pause size={15} aria-hidden /> : <Play size={15} aria-hidden />}
          {playing ? "Pause" : "Play"}
        </button>
        <button type="button" className="button secondary" onClick={restart}>
          <RotateCcw size={14} aria-hidden />Restart
        </button>
        <Segment value={speed} onChange={changeSpeed} options={speedOptions} label="Playback speed" />
      </div>
      <form className="replay-jump" onSubmit={jump}>
        <label className="sr-only" htmlFor="replay-day">Replay day</label>
        <select id="replay-day" value={chosen.day} onChange={event => setDraft({ ...chosen, day: Number(event.target.value) })}>
          {Array.from({ length: dayCount }, (_, index) => <option key={index + 1} value={index + 1}>Day {index + 1}</option>)}
        </select>
        <label className="sr-only" htmlFor="replay-time">Jump time (SGT)</label>
        <input id="replay-time" type="time" step="1" value={chosen.time}
          onChange={event => setDraft({ ...chosen, time: event.target.value })} required />
        <button type="submit" className="button secondary">Jump</button>
      </form>
    </div>
    {error ? <div className="replay-message" role="alert">{error}
      <button type="button" className="button secondary" onClick={retry}>Retry</button>
    </div> : null}
    {jumpError ? <p className="replay-message" role="alert">{jumpError}</p> : null}
  </section>
}
