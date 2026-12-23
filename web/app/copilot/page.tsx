import { Copilot } from "@/components/copilot"
import { liveAiAvailable } from "@/lib/copilot/live"
import { replayManifest } from "@/lib/replay-manifest"

export const metadata = { title: "Industrial AI Copilot" }

export default async function CopilotPage({ searchParams }: { searchParams: Promise<{ machine?: string; horizon?: string }> }) {
  const params = await searchParams
  const initialMachine = replayManifest.machine_ids.find(id => id === params.machine) ?? replayManifest.machine_ids[0]
  const initialHorizon = params.horizon === "60" ? 60 : 120
  return <Copilot key={`${initialMachine}-${initialHorizon}`} initialMachine={initialMachine} initialHorizon={initialHorizon} liveEnabled={liveAiAvailable()} />
}
