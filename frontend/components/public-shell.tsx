"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import styles from "./public-shell.module.css";

const NAV_ITEMS = [
  { href: "/", label: "Beranda" },
  { href: "/products", label: "Produk" },
  { href: "/demo", label: "Demo" },
  { href: "/docs", label: "Docs" },
  { href: "/faq", label: "FAQ" },
];

const isPublicStorefront =
  process.env.NEXT_PUBLIC_DEPLOYMENT_MODE === "public-storefront";

export function PublicShell({
  children,
}: {
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const [menuOpen, setMenuOpen] = useState(false);

  function isActive(href: string) {
    if (href === "/") return pathname === "/";
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  return (
    <div className={styles.page}>
      <header className={styles.navbar}>
        <Link href="/" className={styles.brandLogo} onClick={() => setMenuOpen(false)}>
          <span className={styles.brandIcon} aria-hidden="true">V</span>
          <div>
            <strong>VIRALINMAS</strong>
            <span className={styles.brandSub}>Software & Bot Automation</span>
          </div>
        </Link>

        <button
          type="button"
          className={styles.menuButton}
          aria-expanded={menuOpen}
          aria-label={menuOpen ? "Tutup menu" : "Buka menu"}
          onClick={() => setMenuOpen((current) => !current)}
        >
          <span aria-hidden="true">{menuOpen ? "✕" : "☰"}</span>
        </button>

        <nav className={`${styles.navLinks} ${menuOpen ? styles.navOpen : ""}`} aria-label="Navigasi publik">
          {NAV_ITEMS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={isActive(item.href) ? `${styles.navLink} ${styles.navLinkActive}` : styles.navLink}
              aria-current={isActive(item.href) ? "page" : undefined}
              onClick={() => setMenuOpen(false)}
            >
              {item.label}
            </Link>
          ))}
          {!isPublicStorefront && (
            <Link href="/login" className={styles.adminLink} onClick={() => setMenuOpen(false)}>
              <span>Portal Admin / Owner</span>
              <span aria-hidden="true">→</span>
            </Link>
          )}
        </nav>
      </header>

      <main className={styles.content}>{children}</main>

      <footer className={styles.footer}>
        <div className={styles.footerInner}>
          <div className={styles.footerBrand}>
            <span className={styles.brandIcon} aria-hidden="true">V</span>
            <div>
              <strong>VIRALINMAS</strong>
              <span className={styles.brandSub}>Software & Bot Automation</span>
            </div>
          </div>
          <nav className={styles.footerNav} aria-label="Tautan footer">
            <Link href="/products">Produk</Link>
            <Link href="/demo">Demo</Link>
            <Link href="/docs">Docs</Link>
            <Link href="/faq">FAQ</Link>
            <Link href="/privacy">Privasi</Link>
            <Link href="/terms">Syarat</Link>
            <Link href="/refund-policy">Refund</Link>
            <Link href="/contact">Kontak</Link>
            {!isPublicStorefront && <Link href="/login">Portal Admin / Owner</Link>}
          </nav>
          <p className={styles.footerMeta}>
            © {new Date().getFullYear()} VIRALINMAS. Solusi Otomatisasi & Manajemen Bot Telegram.
          </p>
        </div>
      </footer>
    </div>
  );
}
