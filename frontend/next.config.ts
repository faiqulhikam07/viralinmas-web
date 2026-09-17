import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  async redirects() {
    return [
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
