import payload from "../data/stage_09_snapshot.json"
import type { Snapshot } from "./types"

export const snapshot = payload as unknown as Snapshot

if (snapshot.schema_version !== 1) {
  throw new Error("Rebuild the Stage 09 snapshot for this dashboard version")
}

export const machineIds = snapshot.machines.map(machine => machine.equipment_id)
