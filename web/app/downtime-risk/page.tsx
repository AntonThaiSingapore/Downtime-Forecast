import { FleetMonitor } from "@/components/fleet-monitor"
import { snapshot } from "@/lib/data"

export const metadata = { title: "Downtime Risk" }

export default function DowntimeRisk() {
  const machines = snapshot.machines.map(({ equipment_id, state, forecasts, anomaly, risk_history }) =>
    ({ equipment_id, state, forecasts, anomaly, risk_history }))
  return <FleetMonitor machines={machines} clock={snapshot.clock} />
}
