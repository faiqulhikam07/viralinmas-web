import type { Metadata } from "next";
import "./globals.css";

const isPublicStorefront =
  process.env.NEXT_PUBLIC_DEPLOYMENT_MODE === "public-storefront";

export const metadata: Metadata = {
  title: "VIRALINMAS",
  description: isPublicStorefront
    ? "Katalog produk dan layanan otomasi Telegram VIRALINMAS"
    : "Internal Management Platform",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="id">
      <body>{children}</body>
    </html>
  );
}
