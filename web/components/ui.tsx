import Link from "next/link"
import type { ReactNode } from "react"
import { ArrowRight, CircleCheck, TriangleAlert } from "lucide-react"
import { stateName, withForecastHorizon } from "@/lib/format"
import type { Horizon, MachineState } from "@/lib/types"

export function PageTitle({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <header className="page-heading">
    <div><h1>{title}</h1>{description ? <p>{description}</p> : null}</div>
    {action ? <div className="heading-action">{action}</div> : null}
  </header>
}

export function PanelTitle({ title, detail, action }: { title: string; detail?: string; action?: ReactNode }) {
  return <header className="panel-heading">
    <div><h2>{title}</h2>{detail ? <p>{detail}</p> : null}</div>
    {action}
  </header>
}

export function Segment<T extends string | number>({
  value, options, onChange, label,
}: { value: T; options: { value: T; label: string }[]; onChange: (value: T) => void; label: string }) {
  return <div className="segmented" role="group" aria-label={label}>
    {options.map(option => <button key={option.value} type="button" aria-pressed={value === option.value}
      onClick={() => onChange(option.value)}>{option.label}</button>)}
  </div>
}

const horizons: { value: Horizon; label: string }[] = [{ value: 60, label: "Next 1 hour" }, { value: 120, label: "Next 2 hours" }]
export function HorizonToggle({ value, onChange }: { value: Horizon; onChange: (value: Horizon) => void }) {
  return <Segment value={value} onChange={onChange} options={horizons} label="Forecast horizon" />
}

export function StateBadge({ state }: { state: MachineState | null | undefined }) {
  return <span className={`pill state-${state ?? "unknown"}`}><i aria-hidden="true" />{stateName(state)}</span>
}

export function AlertBadge({ alert }: { alert: boolean | undefined }) {
  if (alert == null) return <span className="pill state-unknown">Unavailable</span>
  return alert ? <span className="pill alert"><TriangleAlert size={13} aria-hidden />Elevated</span>
    : <span className="pill clear"><CircleCheck size={13} aria-hidden />Below cutoff</span>
}

export function ActionLink({ href, children, secondary = false }: { href: string; children: ReactNode; secondary?: boolean }) {
  return <Link className={secondary ? "button secondary" : "button primary"} href={href}>{children}<ArrowRight size={16} aria-hidden /></Link>
}

export function MachineLinks({ ids, machine, section, horizon }: { ids: string[]; machine: string; section: string; horizon: Horizon }) {
  return <nav className="asset-links" aria-label="Choose machine">
    {ids.map(id => <Link key={id} href={withForecastHorizon(`/${section}/${id}`, horizon)} aria-current={machine === id ? "page" : undefined}>{id}</Link>)}
  </nav>
}
