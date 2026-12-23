import path from "node:path";
import type { NextConfig } from "next";

const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
let apiOrigin = "http://localhost:8000";
try {
  apiOrigin = new URL(apiUrl).origin;
} catch {
  apiOrigin = apiUrl;
}
const supabaseOrigins = [
  "https://*.supabase.co",
  "https://*.supabase.in",
  "https://*.supabase.auth.cc",
];
const devScriptPolicy =
  process.env.NODE_ENV === "development" ? " 'unsafe-eval'" : "";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  outputFileTracingRoot: path.resolve(__dirname),
  async headers() {
    return [
      {
        source: "/(.*)",
        headers: [
          {
            key: "X-Content-Type-Options",
            value: "nosniff",
          },
          {
            key: "X-Frame-Options",
            value: "DENY",
          },
          {
            key: "Referrer-Policy",
            value: "strict-origin-when-cross-origin",
          },
          {
            key: "Content-Security-Policy",
            value: [
              "default-src 'self'",
              `script-src 'self' 'unsafe-inline'${devScriptPolicy} ${supabaseOrigins.join(" ")}`,
              `style-src 'self' 'unsafe-inline' ${supabaseOrigins.join(" ")}`,
              `img-src 'self' data: blob: ${supabaseOrigins.join(" ")}`,
              `connect-src 'self' ${apiOrigin} ${supabaseOrigins.join(" ")}`,
              `font-src 'self' ${supabaseOrigins.join(" ")}`,
              "object-src 'none'",
              "base-uri 'self'",
              "frame-ancestors 'none'",
            ].join("; "),
          },
          {
            key: "Strict-Transport-Security",
            value: "max-age=31536000; includeSubDomains; preload",
          },
        ],
      },
    ];
  },
};

export default nextConfig;
