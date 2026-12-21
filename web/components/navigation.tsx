"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  Activity, ArrowUpRight, BookOpen, ChartNoAxesCombined, Clock3,
  Factory, Gauge, LayoutDashboard, ScanLine, Workflow, Wrench,
} from "lucide-react"
import { formatClock } from "@/lib/format"
import type { Clock } from "@/lib/types"

const sections = [
  { heading: "Operations", items: [
    { label: "Overview", href: "/overview", icon: LayoutDashboard },
    { label: "Downtime Risk", href: "/downtime-risk", icon: Gauge },
    { label: "Investigation", href: "/investigation", icon: Wrench },
    { label: "Forecasts", href: "/forecasts", icon: ChartNoAxesCombined },
    { label: "Explainable AI", href: "/explainability", icon: ScanLine },
  ] },
  { heading: "Project", items: [
    { label: "Validation", href: "/validation", icon: Workflow },
    { label: "Methodology", href: "/methodology", icon: BookOpen },
  ] },
]

export function Navigation({ clock }: { clock: Clock }) {
  const path = usePathname()
  return <aside className="sidebar">
    <Link className="brand" href="/downtime-risk">
      <span className="brand-icon"><Activity size={22} strokeWidth={2.3} aria-hidden /></span>
      <span><strong>Downtime Forecast</strong><small>Packaging operations</small></span>
    </Link>
    <nav className="side-nav" aria-label="Main navigation">
      {sections.map(section => <div key={section.heading} className="nav-group">
        <div className="nav-caption">{section.heading}</div>
        {section.items.map(({ label, href, icon: Icon }) => {
          const active = path === href || path.startsWith(href + "/")
          return <Link key={href} href={href} aria-current={active ? "page" : undefined}>
            <Icon size={18} strokeWidth={1.75} aria-hidden />{label}
          </Link>
        })}
      </div>)}
    </nav>
    <div className="sidebar-footer">
      <div className="sidebar-clock"><Clock3 size={17} aria-hidden /><div><strong>Day {clock.day} · {formatClock(clock.at_ms)} SGT</strong><span>Historical snapshot</span></div></div>
      <a href="https://antonthai.dev" target="_blank" rel="noreferrer">Anton Thai <ArrowUpRight size={14} aria-hidden /></a>
    </div>
  </aside>
}

export function Topbar({ clock }: { clock: Clock }) {
  return <div className="topbar">
    <span className="topbar-title"><Factory size={17} strokeWidth={1.8} aria-hidden />Packaging machine fleet</span>
    <div className="topbar-context">
      <span className="snapshot-label"><i aria-hidden="true" />Historical snapshot</span>
      <span className="topbar-time"><Clock3 size={16} aria-hidden />Day {clock.day} · {formatClock(clock.at_ms)} SGT</span>
    </div>
  </div>
}
