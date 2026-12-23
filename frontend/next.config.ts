import type { NextConfig } from "next";

const rawBasePath = (process.env.NEXT_PUBLIC_BASE_PATH || process.env.BASE_PATH || "").trim();
const normalizedBasePath =
  rawBasePath && rawBasePath !== "/"
    ? rawBasePath.startsWith("/")
      ? rawBasePath.replace(/\/+$/, "")
      : `/${rawBasePath.replace(/\/+$/, "")}`
    : "";

const nextConfig: NextConfig = {
  output: "standalone",
  basePath: normalizedBasePath || undefined,
  env: {
    NEXT_PUBLIC_BASE_PATH: normalizedBasePath,
  },
  poweredByHeader: false,
  reactStrictMode: true,
};

export default nextConfig;
