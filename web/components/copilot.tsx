"use client"

import Link from "next/link"
import { ArrowRight, ChevronDown, Send } from "lucide-react"
import { useState, type FormEvent } from "react"
import { QUESTION_LIMIT, tools, type AnswerMode, type CopilotAnswer, type Evidence } from "@/lib/copilot/types"
import { formatReplayDayMentions } from "@/lib/replay-calendar"
import type { Horizon } from "@/lib/types"
import { useReplay } from "./replay-provider"
import { HorizonToggle, PageTitle, PanelTitle } from "./ui"

const exampleQuestions = [
  "Which machine requires the most attention?",
  "Why did the forecast probability change?",
  "What happened during the previous three hours?",
  "Which alarms occurred most frequently?",
  "How much performance loss occurred in the last six hours?",
  "Is the machine behaving unusually?",
]

export function Copilot({ initialMachine, initialHorizon, liveEnabled }: {
  initialMachine: string; initialHorizon: Horizon; liveEnabled: boolean
}) {
  const { manifest, frame, pending: clockPending, error: clockError, seek, formatDay } = useReplay()
  const [machine, setMachine] = useState(initialMachine)
  const [horizon, setHorizon] = useState<Horizon>(initialHorizon)
  const [mode, setMode] = useState<AnswerMode>("deterministic")
  const [question, setQuestion] = useState("")
  const [answer, setAnswer] = useState<CopilotAnswer | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState("")
  const ready = frame && !clockPending && !clockError

  async function ask(text: string) {
    if (!ready || loading || !text.trim()) return
    setQuestion(text)
    setLoading(true)
    setError("")
    try {
      const response = await fetch("/api/copilot", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ equipment_id: machine, at_ms: frame.clock.at_ms, horizon_minutes: horizon, question: text, mode }),
      })
      const payload = await response.json()
      if (!response.ok) {
        setError(payload.error ?? "The Copilot could not answer. Try again.")
        return
      }
      setAnswer(payload)
    } catch {
      setError("The Copilot could not be reached. Try again.")
    } finally {
      setLoading(false)
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void ask(question)
  }

  return <>
    <PageTitle title="Industrial AI Copilot" description="Ask about machine risk and check each finding against the evidence available at the dashboard time." />
    <form className="panel copilot-form" onSubmit={submit}>
      <div className="copilot-scope">
        <div className="copilot-field">
          <label htmlFor="copilot-machine">Machine</label>
          <select id="copilot-machine" value={machine} onChange={event => setMachine(event.target.value)}>
            {manifest.machine_ids.map(id => <option key={id} value={id}>{id}</option>)}
          </select>
        </div>
        <HorizonToggle value={horizon} onChange={setHorizon} />
        {liveEnabled ? <div className="copilot-field">
          <label htmlFor="copilot-mode">Answer mode</label>
          <select id="copilot-mode" value={mode} onChange={event => setMode(event.target.value === "live_ai" ? "live_ai" : "deterministic")}>
            <option value="deterministic">Deterministic analysis</option>
            <option value="live_ai">Live AI tool selection</option>
          </select>
        </div> : null}
      </div>
      <label htmlFor="copilot-question">Question</label>
      <div className="copilot-input">
        <input id="copilot-question" value={question} onChange={event => setQuestion(event.target.value)} maxLength={QUESTION_LIMIT}
          placeholder="What should I investigate on this machine?" required />
        <button className="button primary" type="submit" disabled={!ready || loading || !question.trim()}><Send size={15} aria-hidden />Ask Copilot</button>
      </div>
      <div className="copilot-prompts" role="group" aria-label="Example questions">
        {exampleQuestions.map(example => <button key={example} className="button secondary" type="button" disabled={!ready || loading}
          onClick={() => void ask(example)}>{example}</button>)}
      </div>
      {loading ? <p className="section-note" role="status">Checking the evidence…</p> : null}
      {error ? <p className="copilot-error" role="alert">{formatReplayDayMentions(error, formatDay)}</p> : null}
    </form>
    {answer ? <CopilotResult answer={answer} openAtAnswer={() => seek(answer.context.clock.at_ms)} /> : null}
  </>
}

function CopilotResult({ answer, openAtAnswer }: { answer: CopilotAnswer; openAtAnswer: () => void }) {
  const { formatDay, formatEvidenceTime } = useReplay()
  const { clock, equipment_id, horizon_minutes, lookback_minutes } = answer.context
  const scope = `${formatDay(clock.day)} · ${formatEvidenceTime(clock.at_ms, clock, true)} SGT · ${equipment_id} · ${horizon_minutes}-minute forecast`
  const formatText = (text: string) => formatReplayDayMentions(text, formatDay)
  return <div className="copilot-results">
    <section className="panel copilot-answer" aria-label="Copilot answer">
      <PanelTitle title={answer.question} detail={scope} />
      <div className="copilot-findings">
        <div className="copilot-answer-meta">
          <strong>{answer.mode === "live_ai" ? "Live AI tool selection" : "Deterministic analysis"}</strong>
          <span>Saved forecasts and timestamped evidence</span>
        </div>
        {answer.fallback ? <p className="section-note">{answer.fallback}</p> : null}
        {answer.findings.map(finding => <article key={finding.id} className="copilot-finding">
          <h3>{finding.kind}</h3><p>{formatText(finding.text)}</p>
          {finding.evidence_id ? <a className="copilot-citation" href={`#evidence-${finding.evidence_id}`} onClick={() => {
            const record = document.getElementById(`evidence-${finding.evidence_id}`)
            if (record instanceof HTMLDetailsElement) record.open = true
          }}>{tools[finding.evidence_id][0]} <ArrowRight size={13} aria-hidden /></a> : null}
        </article>)}
      </div>
    </section>
    {answer.evidence.length ? <section className="panel copilot-evidence" aria-label="Sources used">
      <PanelTitle title="Sources used" detail={`${lookback_minutes}-minute lookback for historical queries`} />
      {answer.evidence.map(item => <EvidenceCard key={item.id} item={item} formatText={formatText} openAtAnswer={openAtAnswer} />)}
      {answer.usage ? <p className="copilot-usage section-note">{answer.usage.api_requests} AI requests · {answer.usage.input_tokens} input tokens · {answer.usage.output_tokens} output tokens</p> : null}
    </section> : null}
  </div>
}

function EvidenceCard({ item, formatText, openAtAnswer }: { item: Evidence; formatText: (text: string) => string; openAtAnswer: () => void }) {
  return <details id={`evidence-${item.id}`} className="copilot-source">
    <summary><span><strong>{tools[item.id][0]}</strong><small>{item.source}</small></span><ChevronDown size={16} aria-hidden /></summary>
    <div className="copilot-source-body">
      <p className="section-note">{formatText(item.detail)}</p>
      {item.rows.length ? <div className="table-scroll" tabIndex={0} role="region" aria-label={`${tools[item.id][0]} evidence`}>
        <table><thead><tr>{item.columns.map(column => <th key={column} scope="col">{column}</th>)}</tr></thead>
          <tbody>{item.rows.map((row, index) => <tr key={index}>
            {row.map((value, column) => column === 0 ? <th key={column} scope="row">{formatText(value)}</th> : <td key={column}>{formatText(value)}</td>)}
          </tr>)}</tbody>
        </table>
      </div> : null}
      <Link className="copilot-citation" href={item.href} onClick={item.href === "/validation" ? undefined : openAtAnswer}>
        {item.href === "/validation" ? "Open validation report" : "Open dashboard evidence"} <ArrowRight size={13} aria-hidden />
      </Link>
    </div>
  </details>
}
