"use client"

import { useState } from "react"
import { Activity, ChevronDown, Clock3, Radio, Timer } from "lucide-react"
import { alarmsLabel, duration, formatClock, formatCount, stateName, stateNames, withForecastHorizon } from "@/lib/format"
import type { Clock, Horizon, Machine, MachineState } from "@/lib/types"
import { ActionLink, MachineLinks, PageTitle, PanelTitle, Segment, StateBadge } from "./ui"
import { useReplay } from "./replay-provider"

const filters: { value: "all" | "alarms"; label: string }[] = [
  { value: "all", label: "All events" }, { value: "alarms", label: "Active alarms" },
]

export type InvestigationData = Pick<Machine, "equipment_id" | "state" | "events" | "transitions" | "alarm_counts" | "bins">

export function Investigation({ machine, ids, clock, horizon }: { machine: InvestigationData; ids: string[]; clock: Clock; horizon: Horizon }) {
  const { formatDay, formatEvidenceTime } = useReplay()
  const [filter, setFilter] = useState<"all" | "alarms">("all")
  const [expanded, setExpanded] = useState(false)
  const matched = machine.events.filter(event => filter === "all" || (event.logged_alarm && event.logged_alarm !== "A_000"))
  const shown = expanded ? matched : matched.slice(0, 12)
  const range = clock.at_ms - clock.since_ms
  const downtime = machine.bins.reduce<number | null>((total, row) => {
    if (total == null || row.downtime_seconds == null || row.loss_seconds == null) return null
    return total + row.downtime_seconds + row.loss_seconds
  }, machine.bins.length ? 0 : null)
  const alarmTotal = machine.alarm_counts.reduce((total, row) => total + row.activations, 0)

  return <>
    <PageTitle title={`Machine investigation · ${machine.equipment_id}`}
      description="Inspect machine states, alarms, carton readings, and the source events behind each observation."
      action={<MachineLinks ids={ids} machine={machine.equipment_id} section="investigation" horizon={horizon} />} />
    <div className="summary-grid compact">
      <div className="summary-card"><span className="summary-icon teal"><Activity size={17} aria-hidden /></span>
        <div><p>Current state</p><StateBadge state={machine.state?.state} /></div></div>
      <div className="summary-card"><span className="summary-icon indigo"><Timer size={17} aria-hidden /></span>
        <div><p>Time in current state</p><strong>{duration(machine.state ? (clock.at_ms - machine.state.state_start_ms) / 1000 : null, true)}</strong></div></div>
      <div className="summary-card"><span className="summary-icon amber"><Radio size={17} aria-hidden /></span>
        <div><p>Active alarm</p><strong>{alarmsLabel(machine.state?.logged_alarm)}</strong></div></div>
      <div className="summary-card"><span className="summary-icon violet"><Clock3 size={17} aria-hidden /></span>
        <div><p>Combined disruption in view</p><strong>{duration(downtime)}</strong></div></div>
    </div>
    <section className="panel">
      <PanelTitle title="Operating timeline" detail={`${formatEvidenceTime(clock.since_ms, clock)}–${formatClock(clock.at_ms)} SGT · ${formatDay(clock.day)}`}
        action={<ActionLink secondary href={withForecastHorizon(`/forecasts/${machine.equipment_id}`, horizon)}>View forecasts</ActionLink>} />
      {range > 0 ? <div className="timeline">
        <div className="timeline-track" role="img" aria-label="Recorded states during the selected three-hour window">
          {machine.events.map(event => {
            const left = Math.max(event.start_ms, clock.since_ms)
            const width = Math.max(0, event.observed_end_ms - left) / range
            return width > 0 ? <span key={event.start_ms} className={`timeline-span state-${event.state}`}
              style={{ left: `${100 * (left - clock.since_ms) / range}%`, width: `${100 * width}%` }}
              title={`${stateName(event.state)} · ${formatEvidenceTime(left, clock)}–${formatEvidenceTime(event.observed_end_ms, clock)}`} /> : null
          })}
        </div>
        <div className="timeline-ticks">{[0, 1, 2, 3].map(tick => <span key={tick}>{formatClock(clock.since_ms + tick * range / 3)}</span>)}</div>
        <div className="timeline-legend">{(Object.keys(stateNames) as MachineState[]).map(state => <StateBadge state={state} key={state} />)}</div>
      </div> : <p className="empty">The replay is at the start of {formatDay(1)}.</p>}
    </section>

    <div className="split-grid">
      <section className="panel">
        <PanelTitle title="Production and disruption" detail="Half-hour totals from observed intervals and valid counters" />
        <div className="table-scroll"><table>
          <thead><tr><th scope="col">Starts (SGT)</th><th scope="col">Cartons</th><th scope="col">Downtime</th>
            <th scope="col">Perf. loss</th><th scope="col">Combined</th></tr></thead>
          <tbody>{machine.bins.map(row => <tr key={row.start_ms}>
            <td>{formatEvidenceTime(row.start_ms, clock)}</td><td>{formatCount(row.cartons)}</td><td>{duration(row.downtime_seconds)}</td>
            <td>{duration(row.loss_seconds)}</td><td>{duration(row.downtime_seconds == null || row.loss_seconds == null
              ? null : row.downtime_seconds + row.loss_seconds)}</td>
          </tr>)}</tbody>
        </table></div>
        {machine.bins.length === 0 ? <div className="empty">No completed measurement time in this view.</div> : null}
      </section>
      <section className="panel">
        <PanelTitle title="Alarm Pareto" detail="Recorded activations in the displayed window" />
        {alarmTotal > 0 ? <div className="pareto">{machine.alarm_counts.map((row, index) => <div key={row.alarm_code}>
          <span className="mono">{row.alarm_code}</span>
          <span className="plain-bar"><i style={{ width: `${100 * row.activations / machine.alarm_counts[0].activations}%` }} /></span>
          <strong>{row.activations}</strong>
          <small>{Math.round(100 * machine.alarm_counts.slice(0, index + 1).reduce((total, alarm) => total + alarm.activations, 0) / alarmTotal)}% cumulative</small>
        </div>)}</div> : <p className="empty">No recorded alarm activations in this window.</p>}
      </section>
    </div>
    <div className="split-grid evidence-grid">
      <section className="panel">
        <PanelTitle title="Source event log" detail="Expand an interval to inspect the recorded evidence."
          action={<Segment label="Filter source events" value={filter} options={filters} onChange={value => {
            setFilter(value)
            setExpanded(false)
          }} />} />
        {shown.length ? <div className="event-list">
          {shown.map(event => <details key={event.start_ms}>
            <summary><span className="mono">{formatEvidenceTime(event.start_ms, clock, true)}</span><StateBadge state={event.state} />
              <span>{alarmsLabel(event.logged_alarm)}</span><ChevronDown size={16} aria-hidden /></summary>
            <dl className="event-detail">
              <div><dt>Through (SGT)</dt><dd>{formatEvidenceTime(event.observed_end_ms, clock, true)}{event.closed ? "" : " · open"}</dd></div>
              <div><dt>Source CSV line</dt><dd>{formatCount(event.csv_line)}</dd></div>
              <div><dt>Input counter</dt><dd>{formatCount(event.pi)}</dd></div>
              <div><dt>Output counter</dt><dd>{formatCount(event.po)}</dd></div>
              <div><dt>Valid carton change</dt><dd>{formatCount(event.output_delta)}</dd></div>
              <div><dt>Speed · cartons/h</dt><dd>{formatCount(event.reported_speed)}</dd></div>
            </dl>
          </details>)}
        </div> : <p className="empty">No matching source events in this window.</p>}
        {matched.length > 12 ? <button type="button" className="button secondary more-events" onClick={() => setExpanded(!expanded)}>
          {expanded ? "Show recent 12" : `Show all ${matched.length} events`}
        </button> : null}
      </section>
      <section className="panel">
        <PanelTitle title="Recent state transitions" />
        {machine.transitions.length ? <div className="table-scroll"><table><thead><tr><th scope="col">Time (SGT)</th><th scope="col">From</th><th scope="col">To</th></tr></thead>
          <tbody>{machine.transitions.slice(0, 10).map(row => <tr key={row.transition_ms}>
            <td>{formatEvidenceTime(row.transition_ms, clock, true)}</td><td>{stateName(row.previous_state)}</td><td>{stateName(row.new_state)}</td>
          </tr>)}</tbody></table></div> : <p className="empty">No state changes in this window.</p>}
      </section>
    </div>
  </>
}
