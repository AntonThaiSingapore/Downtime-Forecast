import { Activity, Database, Layers, ScanLine } from "lucide-react"
import { ActionLink, PageTitle, PanelTitle } from "@/components/ui"

export const metadata = { title: "Methodology" }

export default function Methodology() {
  return <>
    <PageTitle title="Data science methodology" description="From interval logs to a timestamped, explainable forecast." />
    <section className="panel pipeline">
      <PanelTitle title="Application data flow" />
      <div className="pipeline-steps">
        <div><Database size={21} aria-hidden /><strong>Machine intervals</strong><span>DuckDB normalizes state, alarm and counter observations.</span></div>
        <div><Layers size={21} aria-hidden /><strong>Features and labels</strong><span>Parquet separates past measurements and future outcomes.</span></div>
        <div><Activity size={21} aria-hidden /><strong>Calibrated risks</strong><span>Frozen classifier pipelines score both rolling horizons.</span></div>
        <div><ScanLine size={21} aria-hidden /><strong>Dashboard evidence</strong><span>A fixed replay archive supplies evidence through the selected clock time.</span></div>
      </div>
    </section>
    <div className="split-grid methods-grid">
      <section className="panel"><PanelTitle title="Intervals and availability" />
        <div className="prose"><p>State intervals use inclusive starts and exclusive ends. The historical timeline includes the confirmed idle records. Open intervals contribute observed time up to the dashboard clock. Counter changes and reported speed become available after the source interval closes.</p>
          <p>Quarter-hour forecasts use those observations as of the origin. A qualifying change in machine state or active alarm can trigger an additional forecast.</p></div></section>
      <section className="panel"><PanelTitle title="Forecast target and features" />
        <div className="prose"><div className="formula">Future disruption = downtime seconds + performance-loss seconds</div>
          <p>A known window is positive when the total reaches 600 seconds. Each horizon counts only time after the origin, including the future portion of an ongoing event.</p>
          <p>Historical inputs include current state, time in that state, recent disruption durations, alarm activations, stop starts, and recorded production measurements.</p></div></section>
      <section className="panel"><PanelTitle title="Chronological validation" />
        <div className="prose"><ol className="method-list">
          <li><strong>Through August</strong> · Fit candidate models and their preprocessing.</li>
          <li><strong>September</strong> · Compare ranking performance, including prevalence and persistence benchmarks.</li>
          <li><strong>October</strong> · Fit probability calibration, compare cutoffs, and freeze the policy.</li>
          <li><strong>November–December</strong> · Evaluate the saved choices, including the ten replay days.</li>
        </ol><ActionLink secondary href="/validation">Verify measured results</ActionLink></div></section>
      <section className="panel"><PanelTitle title="Explanations and anomaly scores" />
        <div className="prose"><p>The one-hour forecast uses a pooled random forest with machine ID. Separate machine models built with XGBoost provide two-hour risk. SHAP starts at a training reference probability and adds or subtracts percentage points for each input.</p>
          <p>Isolation Forest compares the combined observations to that machine’s history. The anomaly flag uses a separate cutoff based on its September scheduled observations.</p></div></section>
      <section className="panel"><PanelTitle title="Point-in-time evidence" />
        <div className="prose"><p>The ten-day archive stores forecast origins and raw event keys. Each browser controls its own clock in Singapore time. The forecast page reveals retrospective outcomes after their windows have ended. Missing readings are shown as unavailable or unknown.</p>
          <p>The Copilot retrieves timestamped evidence and labels model forecasts, calculated statistics, and hypotheses an engineer can verify.</p>
          <ActionLink secondary href="/copilot">Open Industrial AI Copilot</ActionLink></div></section>
      <section className="panel"><PanelTitle title="Reproducible application" />
        <div className="prose"><p>Python packages the compact replay archive from fingerprint-checked inputs. The replay endpoint applies the selected time before returning machine states, forecasts and source events to the dashboard.</p>
          <p>Local evaluation runs from the project workspace. The deployment stage will serve compact replay files and validate the dashboard against the saved outputs.</p></div></section>
    </div>
  </>
}
