import { Activity, Database, Factory, LineChart, ScanLine } from "lucide-react"
import { ActionLink, PageTitle, PanelTitle } from "@/components/ui"
import { formatCount, formatPercent } from "@/lib/format"
import { snapshot } from "@/lib/data"

export const metadata = { title: "Overview" }

export default function Overview() {
  const twoHour = snapshot.validation.metrics.find(row => row.cohort_type === "fleet"
    && row.period === "independent_test" && row.horizon_minutes === 120)
  const replay = snapshot.validation.metrics.find(row => row.cohort_type === "fleet"
    && row.period === "replay" && row.horizon_minutes === 120)
  return <>
    <PageTitle title="Executive overview" description="A portfolio study of short-horizon risk in food and beverage packaging." />
    <section className="overview-hero">
      <div>
        <h2>Investigate the machines most likely to disrupt production.</h2>
        <p>Follow the next one- and two-hour risk for five packaging machines, inspect recent state and alarm changes, and trace every forecast to the observations available at issue time.</p>
        <ActionLink href="/downtime-risk">Open machine risk monitoring</ActionLink>
      </div>
      <div className="hero-flow" aria-label="Project data flow">
        <span><Factory size={21} aria-hidden />Packaging-machine logs</span>
        <span><Database size={21} aria-hidden />Historical inputs and future labels</span>
        <span><Activity size={21} aria-hidden />Frozen risk and alert rules</span>
        <span><ScanLine size={21} aria-hidden />Explanations and unusual patterns</span>
      </div>
    </section>
    <div className="summary-grid validation-kpis">
      <div className="summary-card"><div><p>Packaging machines</p><strong>{snapshot.machines.length}</strong><small>s_1 through s_5</small></div></div>
      <div className="summary-card"><div><p>Held-out replay origins</p><strong>{formatCount(replay?.eligible_origins)}</strong><small>Both horizons available</small></div></div>
      <div className="summary-card"><div><p>Two-hour alert precision</p><strong>{formatPercent(twoHour?.precision, 2)}</strong><small>Independent test</small></div></div>
      <div className="summary-card"><div><p>Two-hour alert recall</p><strong>{formatPercent(twoHour?.recall, 2)}</strong><small>Independent test</small></div></div>
    </div>
    <div className="split-grid">
      <section className="panel">
        <PanelTitle title="Industrial decision" />
        <div className="prose"><p>Production and maintenance engineers can rank machines for investigation and review the events that preceded an alert. Each model estimates the chance of ten or more accumulated minutes of unscheduled downtime and performance loss in the forecast window.</p>
          <p>The data uses historical packaging-machine intervals, recorded alarm codes, and counter or speed measurements that were available by the forecast time.</p></div>
      </section>
      <section className="panel">
        <PanelTitle title="Measured model performance" />
        <div className="prose"><p>The model comparison used chronological partitions. The selected models, calibration, and alert cutoffs were frozen before testing on the independent period, which contains the ten replay days.</p>
          <ActionLink secondary href="/validation"><LineChart size={15} aria-hidden />Review validation</ActionLink></div>
      </section>
    </div>
  </>
}
