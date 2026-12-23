"use client"

import Link from "next/link"
import { usePathname } from "next/navigation"
import {
  Activity, ArrowUpRight, BookOpen, ChartNoAxesCombined, Clock3,
  Gauge, LayoutDashboard, ScanLine, Workflow, Wrench,
} from "lucide-react"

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

export function Navigation() {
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
      <div className="sidebar-clock"><Clock3 size={17} aria-hidden /><div><strong>10 replay days · SGT</strong><span>Historical packaging-machine logs</span></div></div>
      <a href="https://antonthai.dev" target="_blank" rel="noreferrer">Anton Thai <ArrowUpRight size={14} aria-hidden /></a>
    </div>
  </aside>
}
