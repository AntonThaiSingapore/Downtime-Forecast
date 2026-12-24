"use client"

import { useState } from "react"
import { useSearchParams } from "next/navigation"
import {
  Activity, ArrowDownRight, ArrowUpRight, ChevronRight, CircleAlert, Clock3, Crosshair,
  Factory, Fingerprint, ScanLine,
} from "lucide-react"
import { ActionLink, AlertBadge, HorizonToggle, PageTitle, PanelTitle, Segment, StateBadge } from "./ui"
import { Plot, seriesColors } from "./plot"
import { ReplayContent, useReplay } from "./replay-provider"
import type { ReplayFrame } from "@/lib/replay-types"
import {
  alarmsLabel, contributions, duration, formatClock, formatPercent, formatPoints, inputAvailability, triggerName, withForecastHorizon,
} from "@/lib/format"
import type { Clock, Horizon, Risk } from "@/lib/types"

type MonitorMachine = Pick<ReplayFrame["machines"][number],
  "equipment_id" | "state" | "forecasts" | "anomaly" | "risk_history" | "recent_disruption_seconds_60m">
const filters = [{ value: "all", label: "All machines" }, { value: "elevated", label: "Elevated" }] as const

function RiskCell({ risk }: { risk: Risk | undefined }) {
  if (!risk) return <span className="text-muted">Unavailable</span>
  return <div className="risk-cell">
    <strong>{formatPercent(risk.probability)}</strong>
    <div className={`risk-meter ${risk.alert ? "above" : ""}`} title={`Cutoff ${formatPercent(risk.threshold, 2)}`}>
      <i style={{ width: `${risk.probability * 100}%` }} /><b style={{ left: `${risk.threshold * 100}%` }} />
    </div>
  </div>
}

export function FleetMonitor({ machines, clock, initialHorizon }: { machines: MonitorMachine[]; clock: Clock; initialHorizon: Horizon }) {
  const { formatEvidenceTime } = useReplay()
  const [horizon, setHorizon] = useState(initialHorizon)
  const [filter, setFilter] = useState<"all" | "elevated">("all")
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const ranked = machines.toSorted((a, b) => (b.forecasts[horizon]?.probability ?? -1) - (a.forecasts[horizon]?.probability ?? -1))
  const elevated = ranked.filter(machine => machine.forecasts[horizon]?.alert)
  const observed = machines.filter(machine => machine.state != null).length
  const anomalyCount = machines.filter(machine => machine.anomaly?.is_anomaly).length
  const highest = ranked[0]
  const shown = filter === "elevated" ? elevated : ranked
  const selected = shown.find(machine => machine.equipment_id === selectedId) ?? shown[0]
  const forecast = selected?.forecasts[horizon]
  const effects = selected && forecast ? contributions(forecast, selected.equipment_id).slice(0, 3) : []

  return <>
    <PageTitle title="Machine risk monitoring"
      description="Prioritize inspections by forecast risk and review the recent evidence."
      action={<HorizonToggle value={horizon} onChange={setHorizon} />} />
    <div className="summary-grid">
      <div className="summary-card"><span className="summary-icon teal"><Factory size={19} aria-hidden /></span>
        <div><p>Machine states observed</p><strong>{observed}<small> / {machines.length}</small></strong></div></div>
      <div className="summary-card"><span className="summary-icon amber"><CircleAlert size={19} aria-hidden /></span>
        <div><p>Above alert cutoff</p><strong>{elevated.length}</strong></div></div>
      <div className="summary-card"><span className="summary-icon indigo"><Crosshair size={19} aria-hidden /></span>
        <div><p>Highest {horizon === 120 ? "two" : "one"}-hour risk</p>
          <strong>{formatPercent(highest?.forecasts[horizon]?.probability)} <small className="mono">{highest?.equipment_id}</small></strong></div></div>
      <div className="summary-card"><span className="summary-icon violet"><ScanLine size={19} aria-hidden /></span>
        <div><p>Anomaly flags</p><strong>{anomalyCount}</strong></div></div>
    </div>

    <div className="monitor-grid">
      <section className="panel fleet-panel">
        <PanelTitle title="Fleet risk" detail={`Ranked by ${horizon === 120 ? "two-hour" : "one-hour"} probability`}
          action={<Segment value={filter} options={[...filters]} label="Filter machines" onChange={setFilter} />} />
        <div className="table-scroll">
          <table className="fleet-table">
            <thead><tr><th scope="col">Machine</th><th scope="col">Operating state</th>
              <th scope="col" className={horizon === 60 ? "active-column" : ""}>1h risk</th>
              <th scope="col" className={horizon === 120 ? "active-column" : ""}>2h risk</th>
              <th scope="col">Alert</th></tr></thead>
            <tbody>{shown.map(machine => {
              const active = machine.equipment_id === selected?.equipment_id
              return <tr className={active ? "selected-row" : ""} key={machine.equipment_id}>
                <th scope="row"><button type="button" className="machine-button" aria-pressed={active}
                  onClick={() => setSelectedId(machine.equipment_id)}><span className="machine-id">{machine.equipment_id}</span>
                  <ChevronRight size={14} aria-hidden /></button></th>
                <td><StateBadge state={machine.state?.state} /></td>
                <td><RiskCell risk={machine.forecasts[60]} /></td><td><RiskCell risk={machine.forecasts[120]} /></td>
                <td><AlertBadge alert={machine.forecasts[horizon]?.alert} /></td>
              </tr>
            })}</tbody>
          </table>
        </div>
        {shown.length === 0 ? <p className="empty">No machines exceed the selected cutoff.</p> : null}
        <div className="panel-foot"><i aria-hidden="true" />Target · at least 10 minutes of combined downtime and performance loss</div>
      </section>

      <section className="panel detail-card" aria-label="Selected machine">
        {selected ? <>
          <header className="machine-heading"><div><span className="machine-id">{selected.equipment_id}</span>
            <StateBadge state={selected.state?.state} /></div><Activity size={19} aria-hidden /></header>
          <div className="current-risk">
            <span>{horizon === 60 ? "One" : "Two"}-hour downtime risk</span>
            <div><strong>{formatPercent(forecast?.probability, 2)}</strong><AlertBadge alert={forecast?.alert} /></div>
            <small>Alert cutoff {formatPercent(forecast?.threshold, 2)}</small>
          </div>
          <dl className="detail-list">
            <div><dt><Clock3 size={15} aria-hidden />Time in state</dt>
              <dd>{duration(selected.state ? (clock.at_ms - selected.state.state_start_ms) / 1000 : null, true)}</dd></div>
            <div><dt><CircleAlert size={15} aria-hidden />Active alarm</dt><dd>{alarmsLabel(selected.state?.logged_alarm)}</dd></div>
            <div><dt><Activity size={15} aria-hidden />Recent disruption · 1h</dt>
              <dd>{duration(selected.recent_disruption_seconds_60m)}</dd></div>
            <div><dt><Fingerprint size={15} aria-hidden />Anomaly</dt>
              <dd>{selected.anomaly ? selected.anomaly.is_anomaly ? "Flagged" : "Below cutoff" : "Unavailable"}</dd></div>
            <div><dt><ScanLine size={15} aria-hidden />Historical inputs</dt><dd>{inputAvailability(forecast)}</dd></div>
          </dl>
          <div className="forecast-origin">
            {forecast ? <>Forecast issued at <strong>{formatEvidenceTime(forecast.origin_ms, clock, true)} SGT</strong> · {triggerName(forecast.trigger_type)}</> : "Forecast unavailable at this replay time"}
          </div>
          <div className="machine-actions">
            <ActionLink href={withForecastHorizon(`/investigation/${selected.equipment_id}`, horizon)}>Investigate {selected.equipment_id}</ActionLink>
            <ActionLink secondary href={`/copilot?machine=${selected.equipment_id}&horizon=${horizon}`}>Ask Copilot</ActionLink>
          </div>
        </> : <p className="empty">Select a machine to inspect its evidence.</p>}
      </section>

      <section className="panel trend-panel">
        <PanelTitle title="Recent risk trends" detail="Historical forecasts up to the replay clock" />
        <Plot domain={[clock.since_ms, clock.at_ms]} formatX={formatClock} label="Forecast risk by machine and Singapore time"
          series={machines.map((machine, index) => ({
            label: machine.equipment_id, color: seriesColors[index], stepAfter: true,
            points: machine.risk_history.filter(row => row.horizon_minutes === horizon).map(row => [row.origin_ms, row.probability]),
          }))} />
      </section>
      <section className="panel driver-panel">
        <PanelTitle title="Forecast drivers" detail={selected ? `${selected.equipment_id} · ${horizon === 60 ? "1-hour" : "2-hour"} forecast` : undefined} />
        {effects.length ? <ul className="effect-list">
          {effects.map(item => <li key={item.key}><span className={item.change >= 0 ? "raises" : "lowers"}>
            {item.change >= 0 ? <ArrowUpRight size={16} aria-hidden /> : <ArrowDownRight size={16} aria-hidden />}</span>
            <div><strong>{item.label}</strong><small>{item.measurement}</small></div><b>{formatPoints(item.change, 1)}</b></li>)}
        </ul> : <p className="empty">Explanation unavailable.</p>}
        {selected ? <ActionLink secondary href={withForecastHorizon(`/explainability/${selected.equipment_id}`, horizon)}>View explanation</ActionLink> : null}
      </section>
    </div>
  </>
}

export function ReplayFleet() {
  const { frame } = useReplay()
  const initialHorizon = useSearchParams().get("horizon") === "60" ? 60 : 120
  return <ReplayContent>
    {frame ? <FleetMonitor key={initialHorizon} machines={frame.machines} clock={frame.clock} initialHorizon={initialHorizon} /> : null}
  </ReplayContent>
}
