import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  // Üretim imajı yalnızca gereken dosyaları taşır
  output: process.env.NEXT_OUTPUT === "standalone" ? "standalone" : undefined,
  // Next.js, klasöre kendiliğinden AGENTS.md yazmasın
  agentRules: false,
  experimental: { agentUpgrade: false },
};

export default nextConfig;
