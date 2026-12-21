import { notFound, redirect } from "next/navigation"
import { machineIds } from "@/lib/data"
import { isMachineSection, machineSections } from "@/lib/machine-routes"

export function generateStaticParams() {
  return machineSections.map(section => ({ section }))
}

export default async function MachineSection({ params }: { params: Promise<{ section: string }> }) {
  const { section } = await params
  if (!isMachineSection(section)) notFound()
  redirect(`/${section}/${machineIds[0]}`)
}
