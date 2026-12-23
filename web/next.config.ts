import type { NextConfig } from "next"

const config: NextConfig = {
  outputFileTracingIncludes: {
    "/api/replay": ["./data/replay/stage_10_replay_v1.json.gz"],
    "/api/copilot": ["./data/replay/stage_10_replay_v1.json.gz"],
  },
  experimental: {
    // The pinned TypeScript package includes the compiler API.
    useTypeScriptCli: false,
  },
}

export default config
