import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // Footflow's browser UI calls the separate FastAPI service. Static export
  // lets the frontend run on a free static hosting tier without a Node server.
  output: "export",
};

export default nextConfig;
