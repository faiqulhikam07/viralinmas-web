"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { AuthUser, logout } from "@/lib/api";

/* ── tiny inline SVG icons (no extra deps) ────────────────────── */

function IconSearch() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="11" cy="11" r="8" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  );
}

function IconDashboard() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="3" width="7" height="9" rx="1" />
      <rect x="14" y="3" width="7" height="5" rx="1" />
      <rect x="14" y="12" width="7" height="9" rx="1" />
      <rect x="3" y="16" width="7" height="5" rx="1" />
    </svg>
  );
}

function IconChart() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="18" y1="20" x2="18" y2="10" />
      <line x1="12" y1="20" x2="12" y2="4" />
      <line x1="6" y1="20" x2="6" y2="14" />
    </svg>
  );
}

function IconBot() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="3" y="11" width="18" height="10" rx="2" />
      <circle cx="12" cy="5" r="2" />
      <path d="M12 7v4" />
      <line x1="8" y1="16" x2="8" y2="16" />
      <line x1="16" y1="16" x2="16" y2="16" />
    </svg>
  );
}

function IconUsers() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M23 21v-2a4 4 0 0 0-3-3.87" />
      <path d="M16 3.13a4 4 0 0 1 0 7.75" />
    </svg>
  );
}

function IconLog() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
      <polyline points="14 2 14 8 20 8" />
      <line x1="16" y1="13" x2="8" y2="13" />
      <line x1="16" y1="17" x2="8" y2="17" />
    </svg>
  );
}

function IconPayment() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="1" y="4" width="22" height="16" rx="2" ry="2" />
      <line x1="1" y1="10" x2="23" y2="10" />
    </svg>
  );
}

function IconSupport() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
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

function IconMembership() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2" />
      <circle cx="12" cy="7" r="4" />
    </svg>
  );
}

function IconSettings() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z" />
    </svg>
  );
}

function IconChannel() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 12h-4l-3 9L9 3l-3 9H2" />
    </svg>
  );
}

function IconBroadcast() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5" />
      <path d="M19.07 4.93a10 10 0 0 1 0 14.14" />
      <path d="M15.54 8.46a5 5 0 0 1 0 7.07" />
    </svg>
  );
}

function IconTelegram() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="22" y1="2" x2="11" y2="13" />
      <polygon points="22 2 15 22 11 13 2 9 22 2" />
    </svg>
  );
}

function IconBlock() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <line x1="4.93" y1="4.93" x2="19.07" y2="19.07" />
    </svg>
  );
}

function IconConfig() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="16 18 22 12 16 6" />
      <polyline points="8 6 2 12 8 18" />
    </svg>
  );
}

function IconChevron({ open }: { open: boolean }) {
  return (
    <svg
      width="16"
      height="16"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      style={{
        transition: "transform 0.2s ease",
        transform: open ? "rotate(180deg)" : "rotate(0deg)",
      }}
    >
      <polyline points="6 9 12 15 18 9" />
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

/* ── types ──────────────────────────────────────────────────────── */

type MenuItem = {
  href: string;
  label: string;
  icon: React.ReactNode;
};

type Props = {
  user: AuthUser;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
};

/* ── component ─────────────────────────────────────────────────── */

export function AppShell({ user, title, subtitle, children }: Props) {
  const pathname = usePathname();
  const router = useRouter();
  const [paymentOpen, setPaymentOpen] = useState(true);
  const [ownerOpen, setOwnerOpen] = useState(true);
  const [searchQuery, setSearchQuery] = useState("");

  async function signOut() {
    await logout();
    router.replace("/login");
  }

  /* ── menu definition ── */

  const mainMenu: MenuItem[] = [
    { href: "/", label: "Dashboard", icon: <IconDashboard /> },
    { href: "/analytics", label: "Revenue Analytics", icon: <IconChart /> },
    { href: "/bots", label: "Bot Management", icon: <IconBot /> },
  ];

  const paymentMenu: MenuItem[] = [
    { href: "/payment", label: "Payment", icon: <IconPayment /> },
    { href: "/payment/support", label: "Support Inbox", icon: <IconSupport /> },
  ];

  const ownerMenu: MenuItem[] = [
    ...(user.role === "OWNER"
      ? [
          { href: "/admins", label: "Admin Management", icon: <IconUsers /> },
          { href: "/audit-logs", label: "Audit Log", icon: <IconLog /> },
          { href: "/payment/package-management", label: "Package Management", icon: <IconPackage /> },
          { href: "/payment/membership-management", label: "Membership", icon: <IconMembership /> },
          { href: "/payment/settings", label: "Payment Settings", icon: <IconSettings /> },
          { href: "/payment/channels", label: "Payment Channels", icon: <IconChannel /> },
          { href: "/payment/broadcast", label: "Broadcast", icon: <IconBroadcast /> },
          { href: "/payment/broadcast-jobs", label: "Broadcast Jobs", icon: <IconBroadcast /> },
          { href: "/payment/vs-config", label: "VS Config", icon: <IconConfig /> },
          { href: "/telegram-actions", label: "Telegram Actions", icon: <IconTelegram /> },
          { href: "/bot-blocklist", label: "Bot Blocklist", icon: <IconBlock /> },
        ]
      : [
          { href: "/audit-logs", label: "Audit Log", icon: <IconLog /> },
        ]),
  ];

  /* ── active detection ── */

  function isActive(href: string) {
    if (href === "/") return pathname === "/";

    if (href === "/payment") {
      return (
        pathname.startsWith("/payment") &&
        !pathname.startsWith("/payment/support") &&
        !pathname.startsWith("/payment/package-management") &&
        !pathname.startsWith("/payment/membership-management") &&
        !pathname.startsWith("/payment/vs-config") &&
        !pathname.startsWith("/payment/settings") &&
        !pathname.startsWith("/payment/channels") &&
        !pathname.startsWith("/payment/broadcast") &&
        !pathname.startsWith("/payment/broadcast-jobs")
      );
    }

    if (href === "/payment/broadcast") {
      return (
        pathname.startsWith("/payment/broadcast") &&
        !pathname.startsWith("/payment/broadcast-jobs")
      );
    }

    return pathname.startsWith(href);
  }

  /* ── filter menu items by search ── */

  function filterItems(items: MenuItem[]) {
    if (!searchQuery.trim()) return items;
    const q = searchQuery.toLowerCase();
    return items.filter((item) => item.label.toLowerCase().includes(q));
  }

  const filteredMain = filterItems(mainMenu);
  const filteredPayment = filterItems(paymentMenu);
  const filteredOwner = filterItems(ownerMenu);

  /* ── render ── */

  return (
    <div className="appLayout">
      <aside className="sidebar">
        {/* ── Brand ── */}
        <div className="sidebarBrand">
          <div className="brandLogo">
            <span className="brandIcon">V</span>
            <div>
              <strong>VIRALINMAS</strong>
              <span className="brandSub">Web Management</span>
            </div>
          </div>
        </div>

        {/* ── Search ── */}
        <div className="sidebarSearch">
          <IconSearch />
          <input
            type="text"
            placeholder="Cari menu..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
          <kbd>⌘K</kbd>
        </div>

        {/* ── Main nav ── */}
        <nav className="sidebarNav">
          {filteredMain.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className={isActive(item.href) ? "navItem active" : "navItem"}
            >
              <span className="navIcon">{item.icon}</span>
              <span className="navLabel">{item.label}</span>
            </Link>
          ))}
        </nav>

        {/* ── Payment section ── */}
        <div className="sidebarSection">
          <button
            className="sectionHeader"
            onClick={() => setPaymentOpen(!paymentOpen)}
          >
            <span>Payment</span>
            <IconChevron open={paymentOpen} />
          </button>
          {paymentOpen && (
            <nav className="sidebarNav">
              {filteredPayment.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className={isActive(item.href) ? "navItem active" : "navItem"}
                >
                  <span className="navIcon">{item.icon}</span>
                  <span className="navLabel">{item.label}</span>
                </Link>
              ))}
            </nav>
          )}
        </div>

        {/* ── Owner / Management section ── */}
        <div className="sidebarSection">
          <button
            className="sectionHeader"
            onClick={() => setOwnerOpen(!ownerOpen)}
          >
            <span>Management</span>
            <IconChevron open={ownerOpen} />
          </button>
          {ownerOpen && (
            <nav className="sidebarNav">
              {filteredOwner.map((item) => (
                <Link
                  key={item.href}
                  href={item.href}
                  className={isActive(item.href) ? "navItem active" : "navItem"}
                >
                  <span className="navIcon">{item.icon}</span>
                  <span className="navLabel">{item.label}</span>
                </Link>
              ))}
            </nav>
          )}
        </div>

        {/* ── spacer ── */}
        <div style={{ flex: 1 }} />

        {/* ── Footer ── */}
        <div className="sidebarFooter">
          <div className="footerUser">
            <div className="userAvatar">
              {user.username.charAt(0).toUpperCase()}
            </div>
            <div>
              <strong>{user.username}</strong>
              <span>{user.role}</span>
            </div>
          </div>
          <button onClick={signOut} className="logoutBtn" title="Logout">
            <IconLogout />
          </button>
        </div>
      </aside>

      <main className="appContent">
        <header className="pageHeader">
          <div>
            <p className="brand">VIRALINMAS</p>
            <h1>{title}</h1>
            {subtitle && <p className="subtitle">{subtitle}</p>}
          </div>
        </header>
        {children}
      </main>
    </div>
  );
}