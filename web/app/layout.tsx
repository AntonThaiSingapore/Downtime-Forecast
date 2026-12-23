import type { Metadata } from "next"
import type { ReactNode } from "react"
import { GeistSans } from "geist/font/sans"
import { GeistMono } from "geist/font/mono"
import { Navigation } from "@/components/navigation"
import { ReplayBar } from "@/components/replay-bar"
import { ReplayProvider } from "@/components/replay-provider"
import { replayManifest } from "@/lib/replay-manifest"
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
        <Navigation />
        <ReplayProvider manifest={replayManifest}>
          <div className="workspace">
            <ReplayBar />
            <main id="main-content" className="content">{children}</main>
          </div>
        </ReplayProvider>
      </div>
    </body>
  </html>
}
