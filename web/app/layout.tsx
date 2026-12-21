import type { Metadata } from "next"
import type { ReactNode } from "react"
import { GeistSans } from "geist/font/sans"
import { GeistMono } from "geist/font/mono"
import { Navigation, Topbar } from "@/components/navigation"
import { snapshot } from "@/lib/data"
import "./globals.css"

export const metadata: Metadata = {
  title: { default: "Downtime Forecast", template: "%s · Downtime Forecast" },
  description: "Historical risk monitoring and evidence for five packaging machines.",
}

export default function RootLayout({ children }: { children: ReactNode }) {
  return <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable}`}>
    <body>
      <a className="skip-link" href="#main-content">Skip to content</a>
      <div className="shell">
        <Navigation clock={snapshot.clock} />
        <div className="workspace">
          <Topbar clock={snapshot.clock} />
          <main id="main-content" className="content">{children}</main>
        </div>
      </div>
    </body>
  </html>
}
