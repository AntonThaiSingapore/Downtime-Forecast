# Stage 13 · GitHub and Vercel

The goal is to trace a public URL back to exactly the files that built it. For this showcase the production dashboard traces to Git commit `9fc7e31`. The portfolio link is a separate app on portfolio commit `6cfdd3f`. [Release guide](../docs/DEPLOYMENT_GUIDE.md)

## Follow the source

A commit identifies a snapshot and its history. A branch name moves as commits are added. A push sends commits to GitHub. Vercel builds an identified commit and records the target environment. The domain points to an active deployment. The source tree can match another commit even when the commits have different IDs because their parent or metadata differs.

Read the current branch and its commit, and check which files you have changed.

```bash
git status --short --branch
git log -1 --oneline
git show --stat 9fc7e31
```

Use the deployed commit's full ID in the release guide. The default GitHub branch and the source of an approved deployment can differ. Use a dedicated branch when preparing new portfolio work for review.

## Work the example

On the live screen the first example shows **79.47%** for machine `s_1` at 10:16:01 SGT. Trace that screen to the production deployment and commit, then inspect the manifest and API route in that commit. The origin and model value are part of the archived data, and the page labels the day in the visitor's browser. [Replay manifest](../web/data/replay/stage_10_manifest.json) · [Replay route](../web/app/api/replay/route.ts#L8)

**Practice.** Identify which Vercel project would change if you edited only `src/pages/index.astro` in the portfolio repository. Then name the Git commit you would check to reproduce the dashboard.

**Suggested answer.** The portfolio project builds the Astro page and its link. The dashboard remains a different project, built from dashboard commit `9fc7e31` for this release.

**Technical Q&A.** How would you prove that a cloud build uses the files you tested? Compare the deployment commit with the tested commit, check the build settings and lockfile, and run a known browser and API scenario on the deployed URL. [Run and verify the demo](../docs/DEPLOYMENT_GUIDE.md)
