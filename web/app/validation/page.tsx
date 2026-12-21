import { ValidationDashboard } from "@/components/validation"
import { snapshot } from "@/lib/data"

export const metadata = { title: "Validation" }

export default function ValidationPage() {
  const { metrics, workload, candidates, policies, calibration, curves } = snapshot.validation
  return <ValidationDashboard data={{ metrics, workload, candidates, policies, calibration, curves }} />
}
