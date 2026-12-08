import type { NextConfig } from "next";

// The browser calls /api/v1 on the Next.js origin and Next forwards it to
// FastAPI, so the refresh cookie (SameSite=Strict, path /api/v1/auth) stays
// first-party. Server-only setting, not exposed to the browser. It is read at
// build time: the rewrite destination is fixed in the build output, so set
// BACKEND_URL when running `next build`, not only when starting the server.
const backendUrl = process.env.BACKEND_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  // A self-contained server in .next/standalone for the container image.
  output: "standalone",
  experimental: {
    agentUpgrade: "security",
  },
  cacheComponents: true,
  // Next's gzip buffers a proxied text/event-stream until it ends, so a chat
  // answer arrived all at once (L-05). Compression belongs to the reverse
  // proxy in production, which must also leave event streams unbuffered.
  compress: false,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "X-Content-Type-Options", value: "nosniff" },
          // A page that holds a secret link (/s/[token]) sets `no-referrer` itself.
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
          // Ignored over plain HTTP; with HTTPS it pins the host for a year.
          { key: "Strict-Transport-Security", value: "max-age=31536000" },
          { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=()" },
          { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
          // Not forbidden by anything the app does, and each closes a known
          // injection route. There is no `script-src` on purpose: Next applies a
          // nonce only while rendering a request, so a nonce policy would make every
          // page dynamic and give up the prerendered shells (cacheComponents). The
          // static-friendly route is hashes (`experimental.sri`), not tried yet.
          // See docs/frontend-session-cookie-plan.md, G6.
          {
            key: "Content-Security-Policy",
            value: "frame-ancestors 'none'; base-uri 'self'; object-src 'none'; form-action 'self'",
          },
          { key: "X-Frame-Options", value: "DENY" },
        ],
      },
    ];
  },
  async rewrites() {
    return [{ source: "/api/v1/:path*", destination: `${backendUrl}/api/v1/:path*` }];
  },
};

export default nextConfig;
