"use client"

import { useState } from "react"
import { algorithmName, duration, formatClock, formatPercent, inputAvailability, scopeName, triggerName, withForecastHorizon } from "@/lib/format"
import type { Clock, Horizon, Machine } from "@/lib/types"
import { ActionLink, AlertBadge, HorizonToggle, MachineLinks, PageTitle, PanelTitle, Segment } from "./ui"
import { Plot } from "./plot"
import { useReplay } from "./replay-provider"

export type ForecastData = Pick<Machine, "equipment_id" | "forecasts" | "risk_history" | "retrospective">
const times = [{ value: "issued", label: "Forecast history" }, { value: "outcomes", label: "Retrospective outcomes" }] as const

export function Forecasts({ machine, ids, clock, initialHorizon }: { machine: ForecastData; ids: string[]; clock: Clock; initialHorizon: Horizon }) {
  const { formatEvidenceTime } = useReplay()
  const [horizon, setHorizon] = useState(initialHorizon)
  const [view, setView] = useState<"issued" | "outcomes">("issued")
  const current = machine.forecasts[horizon]
  const past = machine.risk_history.filter(row => row.horizon_minutes === horizon)
  const outcomes = machine.retrospective.filter(row => row.horizon_minutes === horizon)

  return <>
    <PageTitle title={`Downtime forecasts · ${machine.equipment_id}`}
      description="Risk of at least ten minutes of accumulated unscheduled downtime and performance loss."
      action={<MachineLinks ids={ids} machine={machine.equipment_id} section="forecasts" horizon={horizon} />} />
    <div className="split-grid forecast-grid">
      <section className="panel">
        <PanelTitle title="Probability over time" detail="Issued forecasts in Singapore time"
          action={<HorizonToggle value={horizon} onChange={setHorizon} />} />
        <Plot domain={[clock.since_ms, clock.at_ms]} formatX={formatClock}
          label={`Recorded ${horizon}-minute risk and alert cutoff for ${machine.equipment_id}`}
          series={[
            { label: `${horizon === 60 ? "One" : "Two"}-hour probability`, color: "#10816e", stepAfter: true,
              points: past.map(row => [row.origin_ms, row.probability]) },
            ...(current ? [{ label: "Alert cutoff", color: "#a65525", dashed: true,
              points: [[clock.since_ms, current.threshold], [clock.at_ms, current.threshold]] as [number, number][] }] : []),
          ]} />
      </section>
      <section className="panel forecast-ticket">
        <PanelTitle title="Latest forecast" detail={current ? `${algorithmName(current.algorithm)} · ${scopeName(current.scope)}` : undefined} />
        <div className="ticket-risk"><strong>{formatPercent(current?.probability, 2)}</strong><AlertBadge alert={current?.alert} /></div>
        {current ? <dl className="detail-list">
          <div><dt>Alert cutoff</dt><dd>{formatPercent(current.threshold, 2)}</dd></div>
          <div><dt>Forecast origin</dt><dd>{formatEvidenceTime(current.origin_ms, clock, true)} SGT</dd></div>
          <div><dt>Forecast window ends</dt><dd>{formatEvidenceTime(current.origin_ms + horizon * 60000, clock)} SGT</dd></div>
          <div><dt>Trigger</dt><dd>{triggerName(current.trigger_type)}</dd></div>
          <div><dt>Historical inputs</dt><dd>{inputAvailability(current)}</dd></div>
          <div><dt>Counter time · last hour</dt><dd>{duration(current.counter_measured_seconds_60m)}</dd></div>
          <div><dt>Recorded speed</dt><dd>{current.latest_reported_speed == null ? "Unavailable" : "Available at issue"}</dd></div>
        </dl> : <p className="empty">A current forecast is unavailable at this replay time.</p>}
        <ActionLink secondary href={withForecastHorizon(`/explainability/${machine.equipment_id}`, horizon)}>Explain probability</ActionLink>
      </section>
    </div>
    <section className="panel">
      <PanelTitle title={view === "issued" ? "Prediction history" : "Completed forecast outcomes"}
        detail={view === "issued" ? "Scheduled and event-driven updates through the replay clock" : "Outcomes for windows that have ended"}
        action={<Segment label="Forecast display" value={view} options={[...times]} onChange={setView} />} />
      {view === "issued" ? <>
        <div className="table-scroll"><table>
          <thead><tr><th scope="col">Issued (SGT)</th><th scope="col">Probability</th><th scope="col">Cutoff</th><th scope="col">Trigger</th><th scope="col">Alert</th></tr></thead>
          <tbody>{past.toReversed().map(row => <tr key={row.origin_ms}>
            <td className="mono">{formatEvidenceTime(row.origin_ms, clock, true)}</td><td>{formatPercent(row.probability, 2)}</td><td>{formatPercent(row.threshold, 2)}</td>
            <td>{triggerName(row.trigger_type)}</td><td><AlertBadge alert={row.alert} /></td>
          </tr>)}</tbody>
        </table></div>
        {past.length === 0 ? <p className="empty">No forecast history by this time.</p> : null}
      </> : <>
        <div className="table-scroll"><table>
          <thead><tr><th scope="col">Issued (SGT)</th><th scope="col">Window ended</th><th scope="col">Risk</th>
            <th scope="col">Recorded disruption</th><th scope="col">Outcome</th></tr></thead>
          <tbody>{outcomes.map(row => <tr key={row.origin_ms}>
            <td className="mono">{formatEvidenceTime(row.origin_ms, clock, true)}</td><td>{formatEvidenceTime(row.window_end_ms, clock)}</td>
            <td>{formatPercent(row.probability, 2)}</td><td>{duration(row.operational_downtime_ms == null ? null : row.operational_downtime_ms / 1000)}</td>
            <td>{row.target == null ? "Unknown" : row.target === 1 ? "At least 10 min" : "Below 10 min"}</td>
          </tr>)}</tbody>
        </table></div>
        {outcomes.length === 0 ? <p className="empty">No forecast windows have ended in this view.</p> : null}
      </>}
    </section>
  </>
}
