import type { NextConfig } from "next";

const deploymentMode = process.env.NEXT_PUBLIC_DEPLOYMENT_MODE ?? "full";
const isPublicStorefront = deploymentMode === "public-storefront";
const apiBaseUrl = process.env.NEXT_PUBLIC_API_BASE_URL;

if (isPublicStorefront) {
  if (!apiBaseUrl) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL is required in public-storefront mode.",
    );
  }

  let parsedApiBase: URL;
  try {
    parsedApiBase = new URL(apiBaseUrl);
  } catch {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL must be an absolute HTTP(S) URL in public-storefront mode.",
    );
  }

  if (
    !["http:", "https:"].includes(parsedApiBase.protocol) ||
    parsedApiBase.pathname.replace(/\/$/, "") !== "/api/v1" ||
    parsedApiBase.username ||
    parsedApiBase.password ||
    parsedApiBase.search ||
    parsedApiBase.hash
  ) {
    throw new Error(
      "NEXT_PUBLIC_API_BASE_URL must be a credential-free HTTP(S) origin ending in /api/v1.",
    );
  }

  if (
    process.env.CONTEXT === "production" &&
    apiBaseUrl !== "https://api.viralinmas.biz.id/api/v1"
  ) {
    throw new Error(
      "Netlify production must use https://api.viralinmas.biz.id/api/v1.",
    );
  }
}

const nextConfig: NextConfig = {
  reactStrictMode: true,
  async redirects() {
    return [
      ...(isPublicStorefront
        ? [
            { source: "/admin", destination: "/", permanent: false },
            { source: "/admin/:path*", destination: "/", permanent: false },
            { source: "/login", destination: "/", permanent: false },
            { source: "/app", destination: "/", permanent: false },
            { source: "/app/:path*", destination: "/", permanent: false },
          ]
        : []),
      // Legacy Control Plane URLs → canonical /admin namespace.
      // Next.js preserves dynamic segments and query strings.
      { source: "/payment/:path*", destination: "/admin/payment/:path*", permanent: false },
      { source: "/analytics/:path*", destination: "/admin/analytics/:path*", permanent: false },
      { source: "/admins/:path*", destination: "/admin/admins/:path*", permanent: false },
      { source: "/audit-logs/:path*", destination: "/admin/audit-logs/:path*", permanent: false },
      { source: "/bot-blocklist/:path*", destination: "/admin/bot-blocklist/:path*", permanent: false },
      { source: "/bots/:path*", destination: "/admin/bots/:path*", permanent: false },
      { source: "/telegram-actions/:path*", destination: "/admin/telegram-actions/:path*", permanent: false },
      // Legacy public store route → canonical product detail.
      { source: "/store/payment-bot", destination: "/products/payment-bot", permanent: false },
    ];
  },
};

export default nextConfig;
