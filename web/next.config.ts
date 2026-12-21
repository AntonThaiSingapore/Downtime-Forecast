import type { NextConfig } from "next"

const config: NextConfig = {
  experimental: {
    // The pinned TypeScript package includes the compiler API.
    useTypeScriptCli: false,
  },
}

export default config
