import { notFound } from "next/navigation"
import { Suspense } from "react"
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
  return <Suspense fallback={<p className="panel empty" role="status">Loading historical evidence…</p>}>
    <ReplayMachineView section={section} id={machineId} global={section === "explainability" ? global_shap : []}
      permutation={section === "explainability" ? permutation : []} />
  </Suspense>
}
