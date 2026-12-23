"use client"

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
  const machine = frame?.machines.find(row => row.equipment_id === id)
  return <ReplayContent>
    {frame && machine ? section === "investigation"
      ? <Investigation key={id} ids={manifest.machine_ids} machine={machine} clock={frame.clock} />
      : section === "forecasts"
        ? <Forecasts key={id} ids={manifest.machine_ids} machine={machine} clock={frame.clock} />
        : <Explanations key={id} ids={manifest.machine_ids} machine={machine} clock={frame.clock}
          global={global} permutation={permutation} /> : null}
  </ReplayContent>
}
