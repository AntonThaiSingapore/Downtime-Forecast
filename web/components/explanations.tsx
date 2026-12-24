"use client"

import { useState } from "react"
import { Fingerprint } from "lucide-react"
import { contributions, featureLabels, formatPercent, formatPoints, withForecastHorizon } from "@/lib/format"
import type { Clock, Forecast, GlobalShap, Horizon, Machine, Permutation } from "@/lib/types"
import { ActionLink, HorizonToggle, MachineLinks, PageTitle, PanelTitle, Segment } from "./ui"
import { useReplay } from "./replay-provider"

export type ExplanationData = Pick<Machine, "equipment_id" | "forecasts" | "anomaly">
const scopes = [{ value: "fleet", label: "Fleet" }, { value: "machine", label: "This machine" }] as const

function Waterfall({ forecast, machine }: { forecast: Forecast; machine: string }) {
  const effects = contributions(forecast, machine)
  let current = forecast.reference_probability
  const bars = effects.map(effect => {
    const before = current
    current += effect.change
    return { ...effect, before, after: current }
  })
  const min = Math.min(0, ...bars.map(bar => bar.after))
  const max = Math.max(1, ...bars.map(bar => bar.after))
  const location = (value: number) => 100 * (value - min) / (max - min)
  return <>
    <div className="explanation-endpoints">
      <div><span>Training reference</span><strong>{formatPercent(forecast.reference_probability, 2)}</strong></div>
      <div><span>Calibrated forecast</span><strong>{formatPercent(forecast.probability, 2)}</strong></div>
    </div>
    <div className="waterfall" aria-label="Signed feature contributions in percentage points">
      {bars.map(bar => <div className="waterfall-row" key={bar.key}>
        <div><strong>{bar.label}</strong><small>{bar.measurement}</small></div>
        <div className="waterfall-track" aria-hidden="true">
          <b style={{ left: `${location(forecast.reference_probability)}%` }} />
          <i className={bar.change >= 0 ? "raises" : "lowers"} style={{
            left: `${location(Math.min(bar.before, bar.after))}%`,
            width: `${100 * Math.abs(bar.change) / (max - min)}%`,
          }} />
        </div>
        <strong className={bar.change >= 0 ? "raises" : "lowers"}>{formatPoints(bar.change)}</strong>
      </div>)}
    </div>
    <div className="panel-foot">Reference plus signed changes reconstructs the forecast.</div>
  </>
}

export function Explanations({ machine, ids, clock, global, permutation, initialHorizon }: {
  machine: ExplanationData; ids: string[]; clock: Clock; global: GlobalShap[]; permutation: Permutation[]; initialHorizon: Horizon;
}) {
  const { formatEvidenceTime } = useReplay()
  const [horizon, setHorizon] = useState(initialHorizon)
  const [scope, setScope] = useState<"fleet" | "machine">("fleet")
  const forecast = machine.forecasts[horizon]
  const ranked = global.filter(row => row.horizon_minutes === horizon &&
    row.equipment_id === (scope === "fleet" ? "fleet" : machine.equipment_id)).slice(0, 8)
  const shuffled = permutation.filter(row => row.horizon_minutes === horizon).slice(0, 5)
  const anomaly = machine.anomaly

  return <>
    <PageTitle title={`Explainable AI · ${machine.equipment_id}`}
      description="Trace the model’s probability to contributing inputs and the separate unusual-pattern score."
      action={<MachineLinks ids={ids} machine={machine.equipment_id} section="explainability" horizon={horizon} />} />
    <div className="split-grid explanation-grid">
      <section className="panel">
        <PanelTitle title="Forecast waterfall" detail={forecast ? `Issued at ${formatEvidenceTime(forecast.origin_ms, clock, true)} SGT · signed SHAP` : undefined}
          action={<HorizonToggle value={horizon} onChange={setHorizon} />} />
        {forecast ? <Waterfall forecast={forecast} machine={machine.equipment_id} /> : <div className="empty">Explanation unavailable.</div>}
      </section>
      <div className="panel-stack">
        <section className="panel">
          <PanelTitle title="Anomaly investigation" detail="Isolation Forest · machine history" />
          {anomaly ? <div className="anomaly-box">
            <span className="summary-icon violet"><Fingerprint size={21} aria-hidden /></span>
            <div><strong>{anomaly.anomaly_score.toFixed(3)}</strong><span className={`pill ${anomaly.is_anomaly ? "alert" : "clear"}`}>
              {anomaly.is_anomaly ? "Flagged" : "Below cutoff"}</span><p>Machine cutoff {anomaly.anomaly_cutoff.toFixed(3)} · {formatEvidenceTime(anomaly.origin_ms, clock)} SGT</p></div>
          </div> : <p className="empty">Anomaly score unavailable.</p>}
          <div className="panel-actions"><ActionLink secondary href={withForecastHorizon(`/investigation/${machine.equipment_id}`, horizon)}>Inspect recorded evidence</ActionLink></div>
        </section>
        <section className="panel">
          <PanelTitle title="Global feature importance" detail="Mean absolute SHAP · replay forecasts"
            action={<Segment label="Global importance cohort" value={scope} options={[...scopes]} onChange={setScope} />} />
          <div className="importance-bars">{ranked.map((row, _, rows) => <div key={row.feature}>
            <div><span>{featureLabels[row.feature]}</span><strong>{(100 * row.mean_abs_shap).toFixed(2)} pp</strong></div>
            <div className="plain-bar"><i style={{ width: `${100 * row.mean_abs_shap / rows[0].mean_abs_shap}%` }} /></div>
          </div>)}</div>
        </section>
      </div>
    </div>
    <section className="panel">
      <PanelTitle title="Permutation importance" detail="Change after shuffling one input on the October cutoff block" />
      <div className="table-scroll"><table><thead><tr><th scope="col">Input</th><th scope="col">Mean average precision drop</th><th scope="col">Mean Brier error increase</th></tr></thead>
        <tbody>{shuffled.map(row => <tr key={row.feature}><td>{featureLabels[row.feature]}</td>
          <td>{row.mean_ap_drop.toFixed(4)}</td><td>{row.mean_brier_increase.toFixed(4)}</td></tr>)}</tbody></table></div>
    </section>
  </>
}
