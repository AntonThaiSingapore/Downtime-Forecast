import { createHash } from "node:crypto"
import { readFileSync } from "node:fs"
import { join } from "node:path"
import { gunzipSync } from "node:zlib"
import { replayManifest } from "./replay-manifest"
import type { ReplayArchive } from "./replay-types"

// Only the verified immutable archive is shared. Each request specifies its own clock.
let archive: ReplayArchive | undefined

export function loadReplayArchive() {
  if (archive) return archive
  const bytes = readFileSync(join(process.cwd(), "data/replay/stage_10_replay_v1.json.gz"))
  if (createHash("sha256").update(bytes).digest("hex") !== replayManifest.archive_sha256) {
    throw new Error("The Stage 10 replay archive does not match its manifest")
  }
  const decoded = JSON.parse(gunzipSync(bytes).toString("utf-8")) as ReplayArchive
  if (decoded.schema_version !== replayManifest.schema_version
    || decoded.machines.map(machine => machine.equipment_id).join() !== replayManifest.machine_ids.join()) {
    throw new Error("The Stage 10 replay archive uses a different schema or fleet")
  }
  archive = decoded
  return archive
}
