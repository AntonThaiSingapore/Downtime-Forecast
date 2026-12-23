"use client"

import { useSearchParams } from "next/navigation"
import { Explanations } from "./explanations"
import { Forecasts } from "./forecasts"
import { Investigation } from "./investigation"
import { ReplayContent, useReplay } from "./replay-provider"
import type { GlobalShap, Permutation } from "@/lib/types"
import type { MachineSection } from "@/lib/machine-routes"

export function ReplayMachineView({ section, id, global, permutation }: {
  section: MachineSection; id: string; global: GlobalShap[]; permutation: Permutation[];
}) {
  const { frame, manifest } = useReplay()
  const initialHorizon = useSearchParams().get("horizon") === "60" ? 60 : 120
  const key = `${id}-${initialHorizon}`
  const machine = frame?.machines.find(row => row.equipment_id === id)
  return <ReplayContent>
    {frame && machine ? section === "investigation"
      ? <Investigation key={key} ids={manifest.machine_ids} machine={machine} clock={frame.clock} horizon={initialHorizon} />
      : section === "forecasts"
        ? <Forecasts key={key} ids={manifest.machine_ids} machine={machine} clock={frame.clock} initialHorizon={initialHorizon} />
        : <Explanations key={key} ids={manifest.machine_ids} machine={machine} clock={frame.clock} initialHorizon={initialHorizon}
          global={global} permutation={permutation} /> : null}
  </ReplayContent>
}
