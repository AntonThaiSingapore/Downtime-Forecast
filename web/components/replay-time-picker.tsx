"use client"

import { ChevronDown } from "lucide-react"
import { useId, useRef, useState } from "react"
import { formatTimeOfDay, parseReplayTime, type TimeOfDay } from "@/lib/replay-clock"

const fields = [
  { key: "hour", label: "Hour", count: 24 },
  { key: "minute", label: "Minute", count: 60 },
  { key: "second", label: "Second", count: 60 },
] as const

export function ReplayTimePicker({ value, onChange }: { value: string; onChange: (time: string) => void }) {
  const id = useId()
  const trigger = useRef<HTMLButtonElement>(null)
  const [draft, setDraft] = useState<{ text: string; parts: TimeOfDay } | null>(null)
  const [invalid, setInvalid] = useState(false)

  function open() {
    const parts = parseReplayTime(value)
    if (!parts) return
    setInvalid(false)
    setDraft({ text: value, parts })
  }

  function close() {
    setDraft(null)
    trigger.current?.focus()
  }

  function edit(text: string) {
    setDraft(current => current && { text, parts: parseReplayTime(text) ?? current.parts })
    setInvalid(false)
  }

  function apply() {
    const time = draft && parseReplayTime(draft.text)
    if (!time) {
      setInvalid(true)
      return
    }
    onChange(formatTimeOfDay(time))
    close()
  }

  return <div className="replay-time" onBlur={event => {
    if (!event.currentTarget.contains(event.relatedTarget)) setDraft(null)
  }} onKeyDown={event => {
    if (event.key === "Escape" && draft) {
      event.preventDefault()
      close()
    }
  }}>
    <button ref={trigger} type="button" className="replay-time__trigger" aria-label={`Jump time (SGT) ${value}`}
      aria-haspopup="dialog" aria-expanded={draft !== null} aria-controls={`${id}-menu`}
      onClick={draft ? close : open} onKeyDown={event => {
        if (event.key === "ArrowDown" && !draft) {
          event.preventDefault()
          open()
        }
      }}>
      {value}<ChevronDown size={14} aria-hidden />
    </button>
    <div id={`${id}-menu`} role="dialog" aria-labelledby={`${id}-label`} className="replay-time__menu" hidden={!draft}>
      {draft ? <>
        <label id={`${id}-label`} htmlFor={`${id}-input`}>24-hour time (SGT)</label>
        <input id={`${id}-input`} type="text" value={draft.text} onChange={event => edit(event.target.value)}
          onFocus={event => event.currentTarget.select()}
          placeholder="HH:MM:SS" autoComplete="off" spellCheck={false} autoFocus
          aria-invalid={invalid || undefined} aria-describedby={invalid ? `${id}-format ${id}-error` : `${id}-format`}
          onKeyDown={event => {
            if (event.key === "Enter") {
              event.preventDefault()
              apply()
            }
          }} />
        <p id={`${id}-format`} className="section-note">Use HH:MM:SS or HH:MM.</p>
        {invalid ? <p id={`${id}-error`} className="replay-time__error" role="alert">Enter a time between 00:00:00 and 23:59:59.</p> : null}
        <div className="replay-time__parts">
          {fields.map(({ key, label, count }) => <div className="replay-time__part" key={key}>
            <label htmlFor={`${id}-${key}`}>{label}</label>
            <select id={`${id}-${key}`} value={draft.parts[key]} onChange={event => {
              edit(formatTimeOfDay({ ...draft.parts, [key]: Number(event.target.value) }))
            }}>
              {Array.from({ length: count }, (_, value) => <option key={value} value={value}>{String(value).padStart(2, "0")}</option>)}
            </select>
          </div>)}
        </div>
        <button type="button" className="button secondary" onClick={apply}>Set time</button>
      </> : null}
    </div>
  </div>
}
