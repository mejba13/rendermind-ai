import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // The browser only talks to this origin, so the sign-in cookie stays first-party.
  async rewrites() {
    return [{ source: "/api/:path*", destination: "http://127.0.0.1:58080/api/:path*" }];
  },
  // Compression would hold back live progress events.
  compress: false,
  // The badge would cover text in a studio that always runs from the dev server.
  devIndicators: false,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
