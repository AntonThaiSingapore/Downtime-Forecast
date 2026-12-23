import { Suspense } from "react"
import { ReplayFleet } from "@/components/fleet-monitor"

export const metadata = { title: "Downtime Risk" }

export default function DowntimeRisk() {
  return <Suspense fallback={<p className="panel empty" role="status">Loading historical evidence…</p>}>
    <ReplayFleet />
  </Suspense>
}
