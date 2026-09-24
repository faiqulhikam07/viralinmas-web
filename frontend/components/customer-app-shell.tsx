"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { CustomerMe, logoutCustomer } from "@/lib/customer-portal";

function IconHome() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M3 9l9-7 9 7v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
      <polyline points="9 22 9 12 15 12 15 22" />
    </svg>
  );
}

function IconPackage() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="16.5" y1="9.4" x2="7.5" y2="4.21" />
      <path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z" />
      <polyline points="3.27 6.96 12 12.01 20.73 6.96" />
      <line x1="12" y1="22.08" x2="12" y2="12" />
    </svg>
  );
}

function IconCreditCard() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="1" y="4" width="22" height="16" rx="2" ry="2" />
      <line x1="1" y1="10" x2="23" y2="10" />
    </svg>
  );
}

function IconCode() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="16 18 22 12 16 6" />
      <polyline points="8 6 2 12 8 18" />
    </svg>
  );
}

function IconClock() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="9" />
      <polyline points="12 7 12 12 15 14" />
    </svg>
  );
}

function IconLogout() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
      <polyline points="16 17 21 12 16 7" />
      <line x1="21" y1="12" x2="9" y2="12" />
    </svg>
  );
}

type Props = {
  user: CustomerMe;
  children: React.ReactNode;
};

export function CustomerAppShell({ user, children }: Props) {
  const pathname = usePathname();
  const router = useRouter();
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [logoutPending, setLogoutPending] = useState(false);
  const [logoutError, setLogoutError] = useState("");

  const navItems = [
    { href: "/app", label: "Ringkasan", icon: <IconHome /> },
    { href: "/app/orders", label: "Pesanan", icon: <IconPackage /> },
    { href: "/app/payments", label: "Pembayaran", icon: <IconCreditCard /> },
    { href: "/app/purchases", label: "Source Code", icon: <IconCode /> },
    { href: "/app/rentals", label: "Rental", icon: <IconClock /> },
  ];

  function isActive(href: string) {
    if (href === "/app") return pathname === "/app";
    return pathname.startsWith(href);
  }

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  async function handleLogout() {
    setLogoutPending(true);
    setLogoutError("");
    try {
      await logoutCustomer();
      router.replace("/");
      router.refresh();
    } catch (error) {
      setLogoutError(
        error instanceof Error
          ? error.message
          : "Logout gagal. Silakan coba lagi.",
      );
    } finally {
      setLogoutPending(false);
    }
  }

  return (
    <div className="customerAppLayout">
      <aside
        className={`customerSidebar ${sidebarCollapsed ? "customerSidebarCollapsed" : ""} ${mobileOpen ? "customerSidebarMobileOpen" : ""}`}
      >
        <div className="customerSidebarBrand">
          <span className="customerBrandIcon">V</span>
          <div>
            <strong>VIRALINMAS</strong>
            <span className="customerBrandSub">Portal Customer</span>
          </div>
          <button
            aria-label={sidebarCollapsed ? "Tampilkan sidebar" : "Sembunyikan sidebar"}
            className="customerSidebarToggle"
            onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
            type="button"
          >
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round" style={{ transform: sidebarCollapsed ? "rotate(180deg)" : "rotate(0deg)", transition: "transform 170ms ease" }}>
              <polyline points="15 18 9 12 15 6" />
            </svg>
          </button>
        </div>

        <nav className="customerSidebarNav" aria-label="Navigasi customer">
          {navItems.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={`customerNavItem ${isActive(item.href) ? "customerNavItemActive" : ""}`}
              aria-current={isActive(item.href) ? "page" : undefined}
              onClick={() => setMobileOpen(false)}
            >
              <span className="customerNavIcon">{item.icon}</span>
              <span className="customerNavLabel">{item.label}</span>
            </Link>
          ))}
        </nav>

        <div className="customerSidebarFooter">
          <div className="customerFooterUser">
            <div className="customerUserAvatar">
              {user.telegram_username
                ? user.telegram_username.charAt(0).toUpperCase()
                : user.telegram_user_id.toString().charAt(0)}
            </div>
            <div className="customerUserInfo">
              <strong>
                {user.telegram_username
                  ? `@${user.telegram_username}`
                  : `Telegram ${user.telegram_user_id}`}
              </strong>
              <small>
                {user.email ?? "Tanpa email"}
              </small>
            </div>
          </div>
          <button
            aria-label="Logout"
            className="customerLogoutBtn"
            disabled={logoutPending}
            onClick={handleLogout}
            title={logoutPending ? "Sedang logout" : "Logout"}
            type="button"
          >
            <IconLogout />
          </button>
        </div>
      </aside>

      {mobileOpen && (
        <button
          aria-label="Tutup navigasi customer"
          className="customerMobileBackdrop"
          onClick={() => setMobileOpen(false)}
          type="button"
        />
      )}

      <main className="customerContent">
        <header className="customerHeader">
          <button
            aria-label="Buka navigasi customer"
            className="customerMobileMenuBtn"
            onClick={() => setMobileOpen(true)}
            type="button"
          >
            <svg
              aria-hidden="true"
              fill="none"
              height="18"
              stroke="currentColor"
              strokeLinecap="round"
              strokeWidth="2"
              viewBox="0 0 24 24"
              width="18"
            >
              <line x1="4" x2="20" y1="6" y2="6" />
              <line x1="4" x2="20" y1="12" y2="12" />
              <line x1="4" x2="20" y1="18" y2="18" />
            </svg>
          </button>
          <span className="customerHeaderTitle">Portal Customer</span>
          <Link href="/" style={{ marginLeft: "auto", fontSize: "0.875rem" }}>
            <span className="panelLink">Kembali ke website/store</span>
          </Link>
        </header>

        <div className="customerBody">
          {logoutError && (
            <div className="errorBox" role="alert">
              {logoutError}
            </div>
          )}
          {children}
        </div>
      </main>
    </div>
  );
}
