import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  // Pin the workspace root to this app — there's an unrelated package-lock.json
  // in the user's home directory that Next.js otherwise mistakes for a monorepo root.
  outputFileTracingRoot: path.join(__dirname),
};

export default nextConfig;
