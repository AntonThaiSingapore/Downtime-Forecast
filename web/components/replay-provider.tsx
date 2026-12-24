"use client"

import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react"
import { formatEvidenceClock } from "@/lib/format"
import { browserCalendarDate, formatReplayDate } from "@/lib/replay-calendar"
import { advanceReplay, currentTimeOnDayOne, type Speed } from "@/lib/replay-clock"
import type { ReplayFrame, ReplayManifest } from "@/lib/replay-types"
import type { Clock } from "@/lib/types"

const FRAME_MS = 500
type Anchor = { at: number; wall: number; speed: Speed }
type LoadMode = "frame" | "run" | "jump"
type ReplayControls = {
  manifest: ReplayManifest
  frame: ReplayFrame | null
  playing: boolean
  pending: boolean
  error: string | null
  speed: Speed
  dateLabelsReady: boolean
  formatDay: (day: number) => string
  formatEvidenceTime: (ms: number, clock: Clock, precise?: boolean) => string
  run: () => void
  pause: () => void
  jump: (at: number) => void
  seek: (at: number) => void
  retry: () => void
  changeSpeed: (speed: Speed) => void
}
const ReplayContext = createContext<ReplayControls | null>(null)

export function ReplayProvider({ manifest, children }: { manifest: ReplayManifest; children: ReactNode }) {
  const [frame, setFrame] = useState<ReplayFrame | null>(null)
  const [playing, setPlaying] = useState(false)
  const [pending, setPending] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [speed, setSpeed] = useState<Speed>(1)
  const [dayOneDate, setDayOneDate] = useState<number | null>(null)
  const applied = useRef<number | null>(null)
  const lastRequested = useRef<{ at: number; mode: LoadMode } | null>(null)
  const speedRef = useRef<Speed>(1)
  const anchor = useRef<Anchor | null>(null)
  const request = useRef<AbortController | null>(null)
  const lastTime = manifest.end_ms - 1

  const stopRequest = useCallback(() => {
    request.current?.abort()
    request.current = null
  }, [])

  const load = useCallback(async (at: number, mode: LoadMode = "frame") => {
    if (request.current) return
    const controller = new AbortController()
    request.current = controller
    lastRequested.current = { at, mode }
    try {
      const response = await fetch(`/api/replay?at=${at}`, { signal: controller.signal, cache: "no-store" })
      if (!response.ok) throw new Error("Replay response unavailable")
      const result: ReplayFrame = await response.json()
      // A seek or pause can supersede this response even after the network returns.
      if (request.current !== controller) return
      if (result.clock.at_ms !== at) throw new Error("Unexpected replay clock")
      applied.current = at
      setFrame(result)
      setPending(false)
      setError(null)
      if (at === lastTime) {
        anchor.current = null
        setPlaying(false)
      } else if (mode !== "frame") {
        anchor.current = { at, wall: performance.now(), speed: speedRef.current }
        setPlaying(true)
      }
    } catch {
      if (request.current !== controller) return
      anchor.current = null
      setPlaying(false)
      setPending(false)
      setError("Replay data could not be loaded. Retry to refresh the selected time.")
    } finally {
      if (request.current === controller) request.current = null
    }
  }, [lastTime])

  useEffect(() => {
    let displayedDate = browserCalendarDate(new Date())
    setDayOneDate(displayedDate)
    void load(currentTimeOnDayOne(manifest, Date.now()), "run")
    const timer = window.setInterval(() => {
      const today = browserCalendarDate(new Date())
      if (today !== displayedDate) {
        displayedDate = today
        setDayOneDate(today)
      }
      const active = anchor.current
      if (!active || request.current) return
      const at = advanceReplay(manifest, active.at, performance.now() - active.wall, active.speed)
      if (at !== applied.current) void load(at)
    }, FRAME_MS)
    return () => {
      window.clearInterval(timer)
      anchor.current = null
      stopRequest()
    }
  }, [load, manifest, stopRequest])

  function pause() {
    anchor.current = null
    stopRequest()
    setPlaying(false)
  }

  function run() {
    seek(currentTimeOnDayOne(manifest, Date.now()), "run")
  }

  function seek(at: number, mode: LoadMode = "frame") {
    anchor.current = null
    stopRequest()
    if (mode === "frame") setPlaying(false)
    setPending(true)
    setError(null)
    void load(at, mode)
  }

  function retry() {
    const previous = lastRequested.current
    seek(previous?.at ?? currentTimeOnDayOne(manifest, Date.now()), previous?.mode === "jump" ? "jump" : "frame")
  }

  function changeSpeed(next: Speed) {
    speedRef.current = next
    setSpeed(next)
    if (anchor.current && applied.current != null) {
      stopRequest()
      anchor.current = { at: applied.current, wall: performance.now(), speed: next }
    }
  }

  function formatDay(day: number) {
    return dayOneDate == null ? `Day ${day}` : formatReplayDate(dayOneDate, day)
  }

  return <ReplayContext.Provider value={{
    manifest, frame, playing, pending, error, speed, run, pause, jump: at => seek(at, "jump"), seek, retry, changeSpeed,
    dateLabelsReady: dayOneDate != null, formatDay,
    formatEvidenceTime: (ms, clock, precise) => formatEvidenceClock(ms, clock, precise, formatDay),
  }}>{children}</ReplayContext.Provider>
}

export function useReplay() {
  const context = useContext(ReplayContext)
  if (!context) throw new Error("Replay controls require the replay layout")
  return context
}

export function ReplayContent({ children }: { children: ReactNode }) {
  const { frame, pending, error } = useReplay()
  return <>
    {pending ? <p className="panel empty" role="status">Loading historical evidence…</p> : null}
    {frame ? <div className="replay-content" hidden={pending}>{children}</div> : null}
    {!frame && error ? <p className="panel empty">Use Retry on the replay controls to load this time.</p> : null}
  </>
}
