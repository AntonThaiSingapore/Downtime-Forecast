import { notFound } from "next/navigation"
import { ReplayMachineView } from "@/components/replay-machine"
import { machineIds, snapshot } from "@/lib/data"
import { isMachineSection, machineSections } from "@/lib/machine-routes"

export function generateStaticParams() {
  return machineSections.flatMap(section => machineIds.map(machine => ({ section, machine })))
}

export default async function MachinePage({ params }: { params: Promise<{ section: string; machine: string }> }) {
  const { section, machine: machineId } = await params
  if (!isMachineSection(section) || !machineIds.includes(machineId)) notFound()
  const { global_shap, permutation } = snapshot.validation
  return <ReplayMachineView section={section} id={machineId} global={section === "explainability" ? global_shap : []}
    permutation={section === "explainability" ? permutation : []} />
}
