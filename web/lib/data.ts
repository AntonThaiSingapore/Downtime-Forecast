import payload from "../data/stage_09_snapshot.json"
import { replayManifest } from "./replay-manifest"
import type { Snapshot } from "./types"

export const snapshot = payload as unknown as Snapshot

if (snapshot.schema_version !== 1) {
  throw new Error("Rebuild the Stage 09 snapshot for this dashboard version")
}

export const machineIds = replayManifest.machine_ids
