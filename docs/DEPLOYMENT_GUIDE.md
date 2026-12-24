# Deployment and recovery guide

| Live site | Vercel project | Production source | Deployment |
| --- | --- | --- | --- |
| [Downtime Risk Forecast](https://downtime-risk-forecast.antonthai.dev) | `anton-thai/downtime-risk-forecast` | `vercel-date-labels` at `9fc7e3132c9cf13ef97c7a76572f4ec8ab1c16ec` | `dpl_FAgfmGQvYfdTAv1XzbvyFg8P8UAJ` |
| [Anton Thai portfolio](https://antonthai.dev) | `anton-thai/anton-thai-portfolio` | Portfolio `main` at `6cfdd3fa1cb6874c18f397ae57bb4434a86eded8` | `dpl_4XL3BKd68Wnt6QgWZdDnUHhSbjTq` |

Production was verified on 24 December 2026 SGT. The portfolio's `src/pages/index.astro` uses one data entry for the desktop showcase and mobile menu. Both clicks opened the public dashboard and loaded replay. The dashboard release can be identified by its exact commit even if GitHub's default branch advances. [Dashboard source](https://github.com/AntonThaiSingapore/Downtime-Forecast/tree/9fc7e3132c9cf13ef97c7a76572f4ec8ab1c16ec) · [Portfolio source change](https://github.com/AntonThaiSingapore/anton-thai-portfolio/commit/6cfdd3fa1cb6874c18f397ae57bb4434a86eded8)

## Reproduce the dashboard locally

Open the dashboard checkout in WSL. Use Node.js 24 and the npm lockfile in `web`. The replay archive and manifest are tracked in that checkout. The full CSVs, local DuckDB database, and fitted models belong to the analytical workspace. The historical replay uses saved model outputs and the Copilot uses deterministic tools by default.

```bash
cd web
npm ci
npm run typecheck
npm run build
COPILOT_ALLOW_LIVE_AI=0 npm run start -- --port 3121
```

Open [the local dashboard](http://127.0.0.1:3121/downtime-risk). In another terminal under `web`, install the browser matching the pinned Playwright package if needed. Use a free port and the same URL in both terminals.

```bash
npm exec -- playwright-core install --only-shell chromium
npm run test:replay
npm run test:copilot
COPILOT_TEST_URL=http://127.0.0.1:3121 npm run test:copilot-api
DOWNTIME_TEST_URL=http://127.0.0.1:3121 npm run test:integration
```

The expected counts for this release are 12 replay, 10 Copilot, 3 Copilot API, and 11 integration tests. The browser tests use a controlled browser date to check the displayed date, time-zone independence, and behavior across day jumps. [Test evidence](TEST_REPORT.md#stage-14-portfolio-verification)

## Release workflow

1. Review the intended Git commit and verify the locked production build and tests. The Vercel project uses `web` as its root directory, Next.js as the framework, and `npm run build`. The verified setup uses Node.js 24.
2. With approval, create a Preview from that revision and check the replay and Copilot. Check Vercel's reported target immediately on a new project. The initial attempt for this project was classified as Production and canceled during initialization. Vercel then classified the next build as Preview. [Vercel first-deployment policy](https://vercel.com/docs/deployments/environments#what-counts-as-the-first-deployment)
3. Release the exact verified source to Production after approval. Check the deployment commit, status, and environment in Vercel. Verify the custom domain and certificate before updating any links to it. Vercel DNS already served the parent zone for this release.
4. Check the public page, one replay API response, and one deterministic Copilot answer. Follow the portfolio link from desktop and mobile. The HTTPS check below returns `200 https://downtime-risk-forecast.antonthai.dev/downtime-risk`.

```bash
curl --fail --silent --show-error --location --output /dev/null \
  --write-out '%{http_code} %{url_effective}\n' https://downtime-risk-forecast.antonthai.dev/
```

## Retrieve a known version

The production source is the GitHub commit in the table. Ver. 1F is the separate local recovery point. From the original analytical workspace, verify its bundle and restore it into a new directory.

```bash
git bundle verify 'dashboard-versions/ver. 1F.bundle'
git clone --branch ver-1F 'dashboard-versions/ver. 1F.bundle' dashboard-versions/ver-1F-restored
git -C dashboard-versions/ver-1F-restored rev-parse HEAD
```

The restored commit is `c3f3709a47bda9475c11e3c71193c2953480f02b`. The bundle SHA-256 is `c2eecd83883ffc19dc67c3a7eef8fb2c1bcd6dbbe1a762e25975ac0ac592b433`. To recover a hosted version, first verify the authority, environment, and desired commit, then use the approved production deployment procedure for that commit. [Vercel deployment recovery](https://vercel.com/docs/deployments/rollback-production-deployment)
