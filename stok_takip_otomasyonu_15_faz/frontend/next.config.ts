import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Next.js, klasöre kendiliğinden AGENTS.md yazmasın
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default nextConfig;
