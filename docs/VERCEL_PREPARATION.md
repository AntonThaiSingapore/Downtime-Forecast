# Vercel candidate with browser-local replay dates

The local `vercel-date-labels` branch descends from `ver-1F`. The original workspace and its running preview are the source of ver. 1F. The separate candidate uses the browser's current date for the first replay day and advances one calendar day for each subsequent replay day. The clock and historical evidence use Singapore time.

## Recovery

The local bundle `dashboard-versions/ver. 1F.bundle` contains the `ver-1F` tag at `c3f3709a47bda9475c11e3c71193c2953480f02b`. Its SHA-256 is `c2eecd83883ffc19dc67c3a7eef8fb2c1bcd6dbbe1a762e25975ac0ac592b433`. A test restoration matched all 189 source files, including the uncommitted replay controls present when the bundle was created.

From the original project root, restore ver. 1F into a new local directory with this command.

```bash
git clone --branch ver-1F 'dashboard-versions/ver. 1F.bundle' dashboard-versions/ver-1F-restored
```

## Changed files

| Files | Purpose |
|---|---|
| [replay-calendar.ts](../web/lib/replay-calendar.ts), [format.ts](../web/lib/format.ts) | Format browser-local calendar dates and apply them to evidence labels that cross replay days. |
| [replay-provider.tsx](../web/components/replay-provider.tsx), [replay-bar.tsx](../web/components/replay-bar.tsx) | Read the browser date after hydration, refresh it at local midnight, and show date labels in the clock and date selector. |
| [fleet-monitor.tsx](../web/components/fleet-monitor.tsx), [investigation.tsx](../web/components/investigation.tsx), [forecasts.tsx](../web/components/forecasts.tsx), [explanations.tsx](../web/components/explanations.tsx), [copilot.tsx](../web/components/copilot.tsx) | Use the same date labels for displayed source evidence and answers. |
| [replay.test.mjs](../web/tests/replay.test.mjs), [integration.test.mjs](../web/tests/integration.test.mjs) | Verify calendar rollovers, browser-local dates, the initial server rendering, and replay and evidence behavior. |
| [README](../README.md), [changelog](../CHANGELOG.md), [decision log](../DECISION_LOG.md), [project progress](../PROJECT_PROGRESS.md), [output register](../OUTPUT_FILE_REGISTER.md) | Record the candidate, local verification, and recovery details. |

## Local verification

The candidate passed 12 replay tests, 10 Copilot tests, 3 Copilot API tests, and 11 integration tests. Chromium verified dates in a browser whose calendar differed from Singapore's, the date change at local midnight, leap day, and evidence that crosses into the next replay date. Long date labels fit at 320 px and 390 px. The production build and TypeScript check passed. Its replay archive and saved forecast files match ver. 1F.

From the candidate's `web` directory, use Node.js 24 and run the locked build.

```bash
npm ci
npm run build
npm run typecheck
COPILOT_ALLOW_LIVE_AI=0 npm run start -- --port 3121
```

In a second terminal in the same directory, install the matching Playwright Chromium with `npm exec -- playwright-core install --only-shell chromium` if needed. Run the checks against the candidate's port.

```bash
npm run test:replay
npm run test:copilot
COPILOT_TEST_URL=http://127.0.0.1:3121 npm run test:copilot-api
DOWNTIME_TEST_URL=http://127.0.0.1:3121 npm run test:integration
```

## Vercel handoff

Read-only inspection found no matching project for `AntonThaiSingapore/Downtime-Forecast` in the connected Vercel account and team. The candidate is prepared for the Next.js Git workflow with `web` as its Root Directory and `npm run build` as its build command. Node.js 24 was used for the verified local build. [Vercel Root Directory documentation](https://vercel.com/docs/monorepos#add-a-monorepo-through-the-vercel-dashboard)

Approval is needed to confirm or connect the intended Vercel project, publish the `vercel-date-labels` branch, and create its preview. A push can automatically start a preview on a Git-connected project. Production promotion or domain changes require separate approval. [Vercel GitHub deployment documentation](https://vercel.com/docs/git/vercel-for-github)

## Practice

1. Open the candidate with a browser emulating Los Angeles during Singapore morning. Compare the date label and the SGT clock.
2. Find the 24 December fixture in the replay tests. Calculate the displayed date of the ninth replay day.
3. Restore the bundle in a new directory and run `git rev-parse HEAD` there.

### Suggested answers

1. The date can be one day earlier in Los Angeles. The requested replay times and evidence use SGT.
2. Adding eight calendar days gives Friday, 1 Jan 2027.
3. The restored revision is `c3f3709a47bda9475c11e3c71193c2953480f02b`.

### Interview question

**How did you prevent a server/client date mismatch?** The initial render uses neutral date text and the browser reads its local date after hydration. I encode the calendar date at UTC midnight for day arithmetic, so a local daylight-saving shift does not distort the date sequence.
