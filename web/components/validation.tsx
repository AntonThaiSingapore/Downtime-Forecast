"use client"

import { useState } from "react"
import { algorithmName, duration, formatCount, formatPercent, scopeName, stateName } from "@/lib/format"
import type { CurvePoint, Horizon, MachineState, Period, Validation } from "@/lib/types"
import { HorizonToggle, PageTitle, PanelTitle, Segment } from "./ui"
import { Plot } from "./plot"

const periods: { label: string; value: Period }[] = [
  { label: "Independent test", value: "independent_test" }, { label: "Replay subset", value: "replay" },
]
const charts = [
  { label: "Precision–recall", value: "pr" }, { label: "ROC", value: "roc" }, { label: "Calibration", value: "calibration" },
] as const
const cohorts = [{ label: "By machine", value: "machine" }, { label: "By trigger", value: "trigger" },
  { label: "By issue state", value: "issue_state" }] as const
const diagonal: CurvePoint[] = [[0, 0], [1, 1]]
const policyLabel = (policy: string) => policy === "shared" ? "Shared cutoff" : "Machine-specific cutoffs"

export function ValidationDashboard({ data }: { data: Omit<Validation, "global_shap" | "permutation"> }) {
  const [horizon, setHorizon] = useState<Horizon>(120)
  const [period, setPeriod] = useState<Period>("independent_test")
  const [chart, setChart] = useState<"pr" | "roc" | "calibration">("pr")
  const [cohort, setCohort] = useState<"machine" | "trigger" | "issue_state">("machine")
  const metrics = data.metrics.filter(row => row.horizon_minutes === horizon && row.period === period)
  const fleet = metrics.find(row => row.cohort_type === "fleet")
  const work = data.workload.find(row => row.horizon_minutes === horizon && row.period === period)
  const curves = data.curves[period][horizon]
  const calibration = data.calibration.filter(row => row.period === period && row.horizon_minutes === horizon)
  const candidates = data.candidates.filter(row => row.horizon_minutes === horizon)
    .toSorted((a, b) => b.average_precision - a.average_precision)
  const policies = data.policies.filter(row => row.horizon_minutes === horizon && row.algorithm === fleet?.algorithm && row.scope === fleet.scope)

  if (!fleet) return <p className="empty">Validation metrics are unavailable for this selection.</p>
  return <>
    <PageTitle title="Model validation" description="Evaluate the frozen forecasts on holdout windows with known outcomes."
      action={<HorizonToggle value={horizon} onChange={setHorizon} />} />
    <div className="filter-bar"><Segment label="Evaluation period" options={periods} value={period} onChange={setPeriod} />
      <span>{algorithmName(fleet.algorithm)} · {scopeName(fleet.scope)} · {formatCount(fleet.labeled_origins)} labeled windows</span>
    </div>
    <div className="summary-grid validation-kpis">
      <div className="summary-card"><div><p>Precision</p><strong>{formatPercent(fleet.precision, 2)}</strong><small>Correct among alerts</small></div></div>
      <div className="summary-card"><div><p>Recall</p><strong>{formatPercent(fleet.recall, 2)}</strong><small>Positive windows alerted</small></div></div>
      <div className="summary-card"><div><p>Average precision</p><strong>{fleet.average_precision.toFixed(3)}</strong><small>Risk ranking across cutoffs</small></div></div>
      <div className="summary-card"><div><p>F1</p><strong>{fleet.f1.toFixed(3)}</strong><small>Precision and recall balance</small></div></div>
    </div>
    <div className="split-grid validation-chart-grid">
      <section className="panel">
        <PanelTitle title="Performance curves" action={<Segment options={[...charts]} label="Performance chart" value={chart} onChange={setChart} />} />
        {chart === "pr" ? <Plot label="Precision versus recall" xLabel="Recall" yLabel="Precision" series={[
          { label: "Frozen forecast", color: "#10816e", points: curves.pr },
          { label: "Positive share", color: "#64768a", dashed: true, points: [[0, fleet.positive_rate], [1, fleet.positive_rate]] },
        ]} /> : chart === "roc" ? <Plot label="The receiver operating characteristic curve"
          xLabel="False positive rate" yLabel="True positive rate" series={[
            { label: `Frozen forecast · AUC ${fleet.roc_auc.toFixed(3)}`, color: "#10816e", points: curves.roc },
            { label: "Chance", color: "#64768a", dashed: true, points: diagonal },
          ]} /> : <Plot label="Predicted probability versus observed event share" xLabel="Mean probability" yLabel="Observed positive share" series={[
            { label: "Calibrated", color: "#10816e", points: calibration.filter(row => row.score_type === "calibrated")
              .map(row => [row.mean_probability, row.observed_positive_rate]) },
            { label: "Raw", color: "#b35823", points: calibration.filter(row => row.score_type === "raw")
              .map(row => [row.mean_probability, row.observed_positive_rate]) },
            { label: "Agreement", color: "#64768a", dashed: true, points: diagonal },
          ]} />}
      </section>
      <section className="panel">
        <PanelTitle title="Confusion matrix" detail={`Accuracy ${formatPercent(fleet.accuracy, 2)}`} />
        <div className="matrix">
          <div className="correct"><span>True positive</span><strong>{formatCount(fleet.true_positive)}</strong></div>
          <div className="wrong"><span>False positive</span><strong>{formatCount(fleet.false_positive)}</strong></div>
          <div className="wrong"><span>False negative</span><strong>{formatCount(fleet.false_negative)}</strong></div>
          <div className="correct"><span>True negative</span><strong>{formatCount(fleet.true_negative)}</strong></div>
        </div>
        <dl className="detail-list matrix-facts">
          <div><dt>Forecast availability</dt><dd>{formatPercent(fleet.prediction_coverage, 2)}</dd></div>
          <div><dt>Known outcomes</dt><dd>{formatCount(fleet.labeled_origins)} / {formatCount(fleet.eligible_origins)}</dd></div>
          <div><dt>Brier error</dt><dd>{fleet.brier_score.toFixed(4)}</dd></div>
          <div><dt>Raw Brier error</dt><dd>{fleet.raw_brier_score.toFixed(4)}</dd></div>
        </dl>
      </section>
    </div>
    <section className="panel">
      <PanelTitle title="Performance by cohort" action={<Segment label="Validation cohort" options={[...cohorts]} value={cohort} onChange={setCohort} />} />
      <div className="table-scroll"><table><thead><tr><th scope="col">Cohort</th><th scope="col">Labeled windows</th>
        <th scope="col">Precision</th><th scope="col">Recall</th><th scope="col">F1</th><th scope="col">Average precision</th></tr></thead>
        <tbody>{metrics.filter(row => row.cohort_type === cohort).map(row => <tr key={row.cohort}>
          <th scope="row">{cohort === "issue_state" ? stateName(row.cohort as MachineState) : row.cohort}</th>
          <td>{formatCount(row.labeled_origins)}</td><td>{formatPercent(row.precision, 2)}</td><td>{formatPercent(row.recall, 2)}</td>
          <td>{row.f1?.toFixed(3) ?? "Unavailable"}</td><td>{row.average_precision?.toFixed(3) ?? "Unavailable"}</td>
        </tr>)}</tbody></table></div>
    </section>
    <div className="split-grid">
      <section className="panel">
        <PanelTitle title="October cutoff comparison" detail="Shared and machine-specific cutoffs for the chosen classifier" />
        <div className="table-scroll"><table><thead><tr><th scope="col">Alert policy</th><th scope="col">Precision</th><th scope="col">Recall</th><th scope="col">F1</th></tr></thead>
          <tbody>{policies.map(row => <tr key={row.policy}><td>{policyLabel(row.policy)} {row.selected ? <span className="selected-label">Frozen</span> : null}</td>
            <td>{formatPercent(row.precision, 2)}</td><td>{formatPercent(row.recall, 2)}</td><td>{row.f1.toFixed(4)}</td></tr>)}</tbody>
        </table></div>
      </section>
      <section className="panel">
        <PanelTitle title="Alert workload" detail="Consecutive alerts grouped by machine and horizon" />
        {work ? <dl className="detail-list matrix-facts">
          <div><dt>Alert runs</dt><dd>{formatCount(work.alert_runs)}</dd></div>
          <div><dt>All-negative runs</dt><dd>{formatCount(work.false_alert_runs)}</dd></div>
          <div><dt>Eligible sustained episodes warned</dt><dd>{formatCount(work.episodes_warned)} / {formatCount(work.episodes_with_forecast_opportunity)}</dd></div>
          <div><dt>Median warning lead</dt><dd>{duration(work.median_lead_seconds)}</dd></div>
        </dl> : null}
      </section>
    </div>
    <section className="panel">
      <PanelTitle title="September model comparison" detail="Average precision on the model-selection period" />
      <div className="table-scroll"><table><thead><tr><th scope="col">Classifier or baseline</th><th scope="col">Arrangement</th>
        <th scope="col">Average precision</th><th scope="col">Brier error</th></tr></thead>
        <tbody>{candidates.map(row => <tr key={row.algorithm + row.scope}>
          <th scope="row">{algorithmName(row.algorithm)}</th><td>{scopeName(row.scope)}</td>
          <td>{row.average_precision.toFixed(4)}</td><td>{row.brier_score.toFixed(4)}</td>
        </tr>)}</tbody></table></div>
    </section>
    <p className="section-note">Forecast windows overlap and a disruption can trigger multiple alerts. Forecast performance includes time spent in existing disruptions. Calibration slightly increased Brier error on the independent test for both horizons.</p>
  </>
}
