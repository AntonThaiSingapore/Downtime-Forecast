import { loadReplayArchive } from "@/lib/replay-data"
import { replayManifest } from "@/lib/replay-manifest"
import { replayFrame } from "@/lib/replay-view"

export const dynamic = "force-dynamic"
export const runtime = "nodejs"

export function GET(request: Request) {
  const query = new URL(request.url).searchParams.getAll("at")
  const at = query.length === 1 && /^\d{13}$/.test(query[0]) ? Number(query[0]) : NaN
  if (!Number.isSafeInteger(at) || at < replayManifest.start_ms || at >= replayManifest.end_ms) {
    return Response.json({ error: "Choose an original epoch timestamp within Day 1–Day 10." }, { status: 400 })
  }
  try {
    return Response.json(replayFrame(loadReplayArchive(), replayManifest, at), {
      headers: { "Cache-Control": "private, no-store" },
    })
  } catch (error) {
    console.error("Unable to read replay evidence", error)
    return Response.json({ error: "Replay evidence could not be loaded." }, { status: 503 })
  }
}
