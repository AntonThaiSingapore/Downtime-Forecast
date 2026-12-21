import { notFound } from "next/navigation"
import { Explanations } from "@/components/explanations"
import { Forecasts } from "@/components/forecasts"
import { Investigation } from "@/components/investigation"
import { machineIds, snapshot } from "@/lib/data"
import { isMachineSection, machineSections } from "@/lib/machine-routes"

export function generateStaticParams() {
  return machineSections.flatMap(section => machineIds.map(machine => ({ section, machine })))
}

export default async function MachinePage({ params }: { params: Promise<{ section: string; machine: string }> }) {
  const { section, machine: machineId } = await params
  const machine = snapshot.machines.find(row => row.equipment_id === machineId)
  if (!isMachineSection(section) || !machine) notFound()
  const { equipment_id, state, forecasts, anomaly, risk_history, retrospective, events, transitions, alarm_counts, bins } = machine
  if (section === "investigation") {
    return <Investigation machine={{ equipment_id, state, events, transitions, alarm_counts, bins }}
      ids={machineIds} clock={snapshot.clock} />
  }
  if (section === "forecasts") {
    return <Forecasts machine={{ equipment_id, forecasts, risk_history, retrospective }} ids={machineIds} clock={snapshot.clock} />
  }
  return <Explanations machine={{ equipment_id, forecasts, anomaly }} ids={machineIds}
    global={snapshot.validation.global_shap} permutation={snapshot.validation.permutation} />
}
