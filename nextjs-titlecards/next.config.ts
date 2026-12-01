import type { NextConfig } from "next";

// agentRules: false stops `next dev` writing its own AGENTS.md here; the repo's
// AGENTS.md is the one a coding agent should follow.
const config = { agentRules: false } as NextConfig;
export default config;
