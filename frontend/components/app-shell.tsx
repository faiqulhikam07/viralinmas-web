"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { AuthUser, logout } from "@/lib/api";

/* ── Inline SVG Icons ────────────────────────────────────────── */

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

function IconMedia() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polygon points="23 7 16 12 23 17 23 7" />
      <rect x="1" y="5" width="15" height="14" rx="2" ry="2" />
    </svg>
  );
}

function IconMenfess() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 11.5a8.38 8.38 0 0 1-.9 3.8 8.5 8.5 0 0 1-7.6 4.7 8.38 8.38 0 0 1-3.8-.9L3 21l1.9-5.7a8.38 8.38 0 0 1-.9-3.8 8.5 8.5 0 0 1 4.7-7.6 8.38 8.38 0 0 1 3.8-.9h.5a8.48 8.48 0 0 1 8 8v.5z" />
    </svg>
  );
}

function IconVipPayment() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 2l3.09 6.26L22 9.27l-5 4.87 1.18 6.88L12 17.77l-6.18 3.25L7 14.14 2 9.27l6.91-1.01L12 2z" />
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

function IconCentralPayment() {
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

function IconStore() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z" />
      <line x1="3" y1="6" x2="21" y2="6" />
      <path d="M16 10a4 4 0 0 1-8 0" />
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

function IconProjectFolder() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z" />
      <line x1="12" y1="11" x2="12" y2="17" />
      <line x1="9" y1="14" x2="15" y2="14" />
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

function IconSettings() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="3" />
      <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z" />
    </svg>
  );
}

function IconChevron({ open }: { open: boolean }) {
  return (
    <svg
      width="14"
      height="14"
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

function IconSidebarToggle({ collapsed }: { collapsed: boolean }) {
  return (
    <svg
      width="18"
      height="18"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <rect x="3" y="4" width="18" height="16" rx="2" />
      <line x1="9" y1="4" x2="9" y2="20" />
      {collapsed ? (
        <polyline points="13 9 16 12 13 15" />
      ) : (
        <polyline points="16 9 13 12 16 15" />
      )}
    </svg>
  );
}

function IconClose() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M5 5l14 14M19 5L5 19" />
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

function IconAppearance({ mode }: { mode: ThemeMode }) {
  if (mode === "light") {
    return <span aria-hidden="true">☼</span>;
  }

  if (mode === "dark") {
    return <span aria-hidden="true">☾</span>;
  }

  return <span aria-hidden="true">◐</span>;
}

/* ── Types ─────────────────────────────────────────────────────── */

type MenuItem = {
  href: string;
  label: string;
  icon: React.ReactNode;
  badge?: string;
  badgeColor?: "green" | "blue" | "amber" | "purple";
  external?: boolean;
  disabled?: boolean;
};

type Props = {
  user: AuthUser;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
};

type SidebarMode = "expanded" | "collapsed" | "hidden";
type ThemeMode = "system" | "light" | "dark";

const SIDEBAR_MODE_KEY = "viralinmas-sidebar-mode";
const THEME_KEY = "viralinmas-theme-mode";

/* ── Component ─────────────────────────────────────────────────── */

export function AppShell({ user, title, subtitle, children }: Props) {
  const pathname = usePathname();
  const router = useRouter();
  const [sidebarMode, setSidebarMode] = useState<SidebarMode>("expanded");
  const [overlayOpen, setOverlayOpen] = useState(false);
  const [overlayMounted, setOverlayMounted] = useState(false);
  const [themeMode, setThemeMode] = useState<ThemeMode>("system");
  const [appearanceOpen, setAppearanceOpen] = useState(false);
  const [resolvedTheme, setResolvedTheme] = useState<"light" | "dark">("dark");
  const [preferencesLoaded, setPreferencesLoaded] = useState(false);
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const overlayUnmountTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const openAnimationFrame = useRef<number | null>(null);

  // Section fold/unfold states
  const [botsOpen, setBotsOpen] = useState(true);
  const [paymentOpen, setPaymentOpen] = useState(true);
  const [vcsOpen, setVcsOpen] = useState(true);
  const [projectsOpen, setProjectsOpen] = useState(false);
  const [systemOpen, setSystemOpen] = useState(true);

  useEffect(() => {
    const savedMode = window.localStorage.getItem(SIDEBAR_MODE_KEY);

    if (savedMode === "expanded" || savedMode === "collapsed" || savedMode === "hidden") {
      setSidebarMode(savedMode);
    } else {
      const legacyCollapsed = window.localStorage.getItem("viralinmas-sidebar-collapsed");
      if (legacyCollapsed === "true") {
        setSidebarMode("collapsed");
      }
    }

    const savedTheme = window.localStorage.getItem(THEME_KEY);
    if (savedTheme === "system" || savedTheme === "light" || savedTheme === "dark") {
      setThemeMode(savedTheme);
    }

    setPreferencesLoaded(true);
  }, []);

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");

    const updateResolvedTheme = () => {
      setResolvedTheme(themeMode === "system" ? (media.matches ? "dark" : "light") : themeMode);
    };

    updateResolvedTheme();

    if (typeof media.addEventListener === "function") {
      media.addEventListener("change", updateResolvedTheme);
      return () => media.removeEventListener("change", updateResolvedTheme);
    }

    media.addListener(updateResolvedTheme);
    return () => media.removeListener(updateResolvedTheme);
  }, [themeMode]);

  useEffect(() => {
    if (!preferencesLoaded) {
      return;
    }

    window.localStorage.setItem(SIDEBAR_MODE_KEY, sidebarMode);
  }, [preferencesLoaded, sidebarMode]);

  useEffect(() => {
    if (!preferencesLoaded) {
      return;
    }

    window.localStorage.setItem(THEME_KEY, themeMode);
  }, [preferencesLoaded, themeMode]);

  useEffect(() => {
    return () => {
      if (closeTimer.current) {
        clearTimeout(closeTimer.current);
      }
      if (overlayUnmountTimer.current) {
        clearTimeout(overlayUnmountTimer.current);
      }
      if (openAnimationFrame.current !== null) {
        cancelAnimationFrame(openAnimationFrame.current);
      }
    };
  }, []);

  function setSidebar(next: SidebarMode) {
    setSidebarMode(next);
    setOverlayOpen(false);
    setOverlayMounted(false);
  }

  function openPeek() {
    if (closeTimer.current) {
      clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }

    if (overlayUnmountTimer.current) {
      clearTimeout(overlayUnmountTimer.current);
      overlayUnmountTimer.current = null;
    }

    if (openAnimationFrame.current !== null) {
      cancelAnimationFrame(openAnimationFrame.current);
      openAnimationFrame.current = null;
    }

    if (overlayMounted) {
      setOverlayOpen(true);
      return;
    }

    setOverlayMounted(true);

    openAnimationFrame.current = requestAnimationFrame(() => {
      openAnimationFrame.current = requestAnimationFrame(() => {
        setOverlayOpen(true);
        openAnimationFrame.current = null;
      });
    });
  }

  function closePeek() {
    if (closeTimer.current) {
      clearTimeout(closeTimer.current);
      closeTimer.current = null;
    }

    if (openAnimationFrame.current !== null) {
      cancelAnimationFrame(openAnimationFrame.current);
      openAnimationFrame.current = null;
    }

    setOverlayOpen(false);

    if (overlayUnmountTimer.current) {
      clearTimeout(overlayUnmountTimer.current);
    }

    const exitDelay = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 20 : 190;
    overlayUnmountTimer.current = setTimeout(() => {
      setOverlayMounted(false);
      overlayUnmountTimer.current = null;
    }, exitDelay);
  }

  function schedulePeekClose() {
    if (closeTimer.current) {
      clearTimeout(closeTimer.current);
    }

    closeTimer.current = setTimeout(() => {
      closePeek();
      closeTimer.current = null;
    }, 300);
  }

  const sidebarCollapsed = sidebarMode === "collapsed";
  const sidebarHidden = sidebarMode === "hidden";
  const appLayoutClassName =
    sidebarMode === "hidden"
      ? "appLayout sidebarHidden"
      : sidebarMode === "collapsed"
        ? "appLayout sidebarCollapsed"
        : "appLayout";

  function toggleSidebar() {
    setSidebar(sidebarMode === "collapsed" ? "expanded" : "collapsed");
  }

  async function signOut() {
    await logout();
    router.replace("/login");
  }

  /* ── 1. Overview Menu ── */
  const overviewMenu: MenuItem[] = [
    { href: "/", label: "Dashboard Keseluruhan", icon: <IconDashboard /> },
    { href: "/analytics", label: "Revenue Analytics", icon: <IconChart /> },
  ];

  /* ── 2. Kelola Bot (Bot Engine) ── */
  const botsMenu: MenuItem[] = [
    { href: "/bots", label: "Semua Bot Terdaftar", icon: <IconBot /> },
    { href: "/bots?type=media", label: "Bot Media", icon: <IconMedia />, badge: "Media", badgeColor: "blue" },
    { href: "/bots?type=menfess", label: "Bot Menfess", icon: <IconMenfess />, badge: "Token", badgeColor: "purple" },
    { href: "/bots?type=payment", label: "Bot Payment (VIP)", icon: <IconVipPayment />, badge: "VIP Group", badgeColor: "amber" },
    { href: "/telegram-actions", label: "Telegram Actions", icon: <IconTelegram /> },
    { href: "/bot-blocklist", label: "Bot Blocklist", icon: <IconBlock /> },
  ];

  /* ── 3. Payment Pusat (Central Billing Hub) ── */
  const paymentBotMenu: MenuItem[] = [
    { href: "/payment", label: "Billing & Mutasi", icon: <IconCentralPayment />, badge: "VIP", badgeColor: "blue" },
    { href: "/payment/package-management", label: "Paket VIP", icon: <IconPackage /> },
    { href: "/payment/promos", label: "Promo Management", icon: <IconPackage /> },
    { href: "/payment/membership-management", label: "Membership VIP", icon: <IconMembership /> },
    { href: "/payment/rejoin", label: "Rejoin Management", icon: <IconMembership /> },
    { href: "/payment/manual-sales", label: "Manual Sale", icon: <IconPackage /> },
    { href: "/payment/manual-claims", label: "Manual Claims", icon: <IconPackage /> },
    { href: "/payment/support", label: "Support & Klaim Manual", icon: <IconSupport /> },
    { href: "/payment/channels", label: "Saluran Pembayaran (QRIS/E-Wallet)", icon: <IconChannel /> },
    { href: "/payment/settings", label: "Pengaturan Gateway", icon: <IconSettings /> },
    { href: "/payment/broadcast", label: "Broadcast Pembayaran", icon: <IconBroadcast /> },
    { href: "/payment/broadcast-jobs", label: "Antrean Broadcast", icon: <IconBroadcast /> },
  ];

  /* ── 4. Jual & Sewa Bot (Marketplace) ── */
  const vcsMenu: MenuItem[] = [
    { href: "/payment/talents", label: "Talent Payment Bot", icon: <IconMedia /> },
    { href: "/payment/vs-config", label: "Katalog Talent VCS", icon: <IconMedia /> },
  ];

  /* ── 5. Multi-Project / Persiapan Project Lain ── */
  const otherProjectsMenu: MenuItem[] = [
    { href: "#", label: "+ Siapkan Project Baru", icon: <IconProjectFolder />, badge: "Baru", badgeColor: "blue", disabled: true },
    { href: "#", label: "Project Slot Alpha", icon: <IconStore />, badge: "Standby", badgeColor: "amber", disabled: true },
    { href: "#", label: "Project Slot Beta", icon: <IconStore />, badge: "Standby", badgeColor: "amber", disabled: true },
  ];

  /* ── 6. Sistem & Owner ── */
  const systemMenu: MenuItem[] = [
    { href: "/audit-logs", label: "Audit Log Aktivitas", icon: <IconLog /> },
  ];

  /* ── Active Route Matching ── */
  function isActive(href: string) {
    if (href === "#") return false;
    if (href === "/") return pathname === "/";

    if (href.startsWith("/bots?")) {
      return false; // specific subfilters
    }

    if (href === "/bots") {
      return pathname === "/bots";
    }

    if (href === "/payment") {
      return (
        pathname === "/payment" ||
        (pathname.startsWith("/payment") &&
          !pathname.startsWith("/payment/support") &&
          !pathname.startsWith("/payment/promos") &&
          !pathname.startsWith("/payment/package-management") &&
          !pathname.startsWith("/payment/membership-management") &&
          !pathname.startsWith("/payment/vs-config") &&
          !pathname.startsWith("/payment/settings") &&
          !pathname.startsWith("/payment/channels") &&
          !pathname.startsWith("/payment/broadcast") &&
          !pathname.startsWith("/payment/broadcast-jobs"))
      );
    }

    if (href === "/payment/broadcast") {
      return (
        pathname === "/payment/broadcast" ||
        (pathname.startsWith("/payment/broadcast") &&
          !pathname.startsWith("/payment/broadcast-jobs"))
      );
    }

    return pathname.startsWith(href);
  }

  function renderMenuItem(item: MenuItem) {
    const active = isActive(item.href);

    if (item.disabled) {
      return (
        <div key={item.label} className="navItem disabled" title="Persiapan slot project berikutnya">
          <span className="navIcon">{item.icon}</span>
          <span className="navLabel">{item.label}</span>
          {item.badge && (
            <span className={`menuBadge ${item.badgeColor ?? "blue"}`}>{item.badge}</span>
          )}
          {sidebarCollapsed && <span className="navTooltip" aria-hidden="true">{item.label}</span>}
        </div>
      );
    }

    return (
      <Link
        key={item.label}
        href={item.href}
        target={item.external ? "_blank" : undefined}
        rel={item.external ? "noopener noreferrer" : undefined}
        className={active ? "navItem active" : "navItem"}
        title={sidebarCollapsed ? item.label : undefined}
      >
        <span className="navIcon">{item.icon}</span>
        <span className="navLabel">{item.label}</span>
        {item.badge && (
          <span className={`menuBadge ${item.badgeColor ?? "blue"}`}>{item.badge}</span>
        )}
        {sidebarCollapsed && <span className="navTooltip" aria-hidden="true">{item.label}</span>}
      </Link>
    );
  }

  return (
    <div
      className={`${appLayoutClassName} ${resolvedTheme === "dark" ? "themeDark" : "themeLight"}`}
    >
      {sidebarHidden && (
        <button
          aria-label="Open sidebar"
          className="peekTrigger"
          onClick={() => {
            if (overlayMounted) {
              setOverlayOpen((current) => !current);
            } else {
              openPeek();
            }
          }}
          title="Open sidebar"
          type="button"
        >
          <span aria-hidden="true" />
        </button>
      )}

      {sidebarHidden && overlayMounted && (
        <>
          <button
            aria-label="Close sidebar overlay"
            className={overlayOpen ? "overlayBackdrop overlayBackdropOpen" : "overlayBackdrop"}
            onClick={closePeek}
            type="button"
          />
          <aside
            aria-label="Temporary sidebar overlay"
            className={overlayOpen ? "sidebar sidebarOverlay overlayOpen" : "sidebar sidebarOverlay"}
            onMouseEnter={openPeek}
            onMouseLeave={schedulePeekClose}
          >
            <div className="sidebarBrand">
              <div className="brandLogo">
                <span className="brandIcon">V</span>
                <div>
                  <strong>VIRALINMAS</strong>
                  <span className="brandSub">Owner Control Panel</span>
                </div>
              </div>
              <div className="sidebarActions">
                <button
                  aria-label="Pin sidebar"
                  className="sidebarToggle"
                  onClick={() => setSidebar("expanded")}
                  title="Pin sidebar"
                  type="button"
                  style={{ display: "inline-flex" }}
                >
                  <IconSidebarToggle collapsed={false} />
                </button>
                <button
                  aria-label="Close sidebar"
                  className="sidebarHide"
                  onClick={closePeek}
                  title="Close sidebar"
                  type="button"
                  style={{ display: "inline-flex" }}
                >
                  <IconClose />
                </button>
              </div>
            </div>

            <div className="sidebarScroll">
              <nav className="sidebarNav" aria-label="Navigation overlay">
                {overviewMenu.map(renderMenuItem)}
              </nav>
              <div className="sidebarSection">
                <button className="sectionHeader" onClick={() => setBotsOpen(!botsOpen)} type="button">
                  <span>Kelola Bot Saya</span>
                  <IconChevron open={botsOpen} />
                </button>
                {botsOpen && (
                  <nav className="sidebarNav">
                    {botsMenu.map(renderMenuItem)}
                  </nav>
                )}
              </div>
              <div className="sidebarSection">
                <button className="sectionHeader" onClick={() => setPaymentOpen(!paymentOpen)} type="button">
                  <span>Payment Bot & VIP</span>
                  <IconChevron open={paymentOpen} />
                </button>
                {paymentOpen && (
                  <nav className="sidebarNav">
                    {paymentBotMenu.map(renderMenuItem)}
                  </nav>
                )}
              </div>
              {user.role === "OWNER" && (
                <div className="sidebarSection">
                  <button className="sectionHeader" onClick={() => setVcsOpen(!vcsOpen)} type="button">
                    <span>Talent / VCS</span>
                    <IconChevron open={vcsOpen} />
                  </button>
                  {vcsOpen && (
                    <nav className="sidebarNav">
                      {vcsMenu.map(renderMenuItem)}
                    </nav>
                  )}
                </div>
              )}
              <div className="sidebarSection">
                <button className="sectionHeader" onClick={() => setProjectsOpen(!projectsOpen)} type="button">
                  <span>Proyek Lain (Ekspansi)</span>
                  <IconChevron open={projectsOpen} />
                </button>
                {projectsOpen && (
                  <nav className="sidebarNav">
                    {otherProjectsMenu.map(renderMenuItem)}
                  </nav>
                )}
              </div>
              <div className="sidebarSection">
                <button className="sectionHeader" onClick={() => setSystemOpen(!systemOpen)} type="button">
                  <span>Sistem</span>
                  <IconChevron open={systemOpen} />
                </button>
                {systemOpen && (
                  <nav className="sidebarNav">
                    {systemMenu.map(renderMenuItem)}
                  </nav>
                )}
              </div>
            </div>
            <div className="sidebarFooter">
              <div className="footerUser">
                <div className="userAvatar">
                  {user.username.charAt(0).toUpperCase()}
                </div>
                <div className="userInfo">
                  <strong>{user.username}</strong>
                  <span>{user.role}</span>
                </div>
              </div>
              <button onClick={signOut} className="logoutBtn" title="Logout" type="button">
                <IconLogout />
              </button>
            </div>
          </aside>
        </>
      )}

      {sidebarMode !== "hidden" && (
        <aside className="sidebar">
          {/* ── Brand ── */}
          <div className="sidebarBrand">
            <div className="brandLogo">
              <span className="brandIcon">V</span>
              <div>
                <strong>VIRALINMAS</strong>
                <span className="brandSub">Owner Control Panel</span>
              </div>
            </div>
          </div>

          {/* ── Scrollable nav area ── */}
          <div className="sidebarScroll">
            {/* ── 1. Overview ── */}
            <nav className="sidebarNav">
              {overviewMenu.map(renderMenuItem)}
            </nav>

            {/* ── 2. Kelola Bot (Bot Engine) ── */}
            <div className="sidebarSection">
              <button
                className="sectionHeader"
                onClick={() => setBotsOpen(!botsOpen)}
                type="button"
              >
                <span>Kelola Bot Saya</span>
                <IconChevron open={botsOpen} />
              </button>
              {botsOpen && (
                <nav className="sidebarNav">
                  {botsMenu.map(renderMenuItem)}
                </nav>
              )}
            </div>

            {/* ── 3. Payment Pusat (Central Billing) ── */}
            <div className="sidebarSection">
              <button
                className="sectionHeader"
                onClick={() => setPaymentOpen(!paymentOpen)}
                type="button"
              >
                <span>Payment Bot & VIP</span>
                <IconChevron open={paymentOpen} />
              </button>
              {paymentOpen && (
                <nav className="sidebarNav">
                  {paymentBotMenu.map(renderMenuItem)}
                </nav>
              )}
            </div>

            {/* ── 4. Jual & Sewa Bot (Marketplace) ── */}
            {user.role === "OWNER" && (
              <div className="sidebarSection">
                <button
                  className="sectionHeader"
                  onClick={() => setVcsOpen(!vcsOpen)}
                  type="button"
                >
                  <span>Talent / VCS</span>
                  <IconChevron open={vcsOpen} />
                </button>
                {vcsOpen && (
                  <nav className="sidebarNav">
                    {vcsMenu.map(renderMenuItem)}
                  </nav>
                )}
              </div>
            )}

            {/* ── 5. Multi-Project (Persiapan Project Lain) ── */}
            <div className="sidebarSection">
              <button
                className="sectionHeader"
                onClick={() => setProjectsOpen(!projectsOpen)}
                type="button"
              >
                <span>Proyek Lain (Ekspansi)</span>
                <IconChevron open={projectsOpen} />
              </button>
              {projectsOpen && (
                <nav className="sidebarNav">
                  {otherProjectsMenu.map(renderMenuItem)}
                </nav>
              )}
            </div>

            {/* ── 6. Sistem & Owner ── */}
            <div className="sidebarSection">
              <button
                className="sectionHeader"
                onClick={() => setSystemOpen(!systemOpen)}
                type="button"
              >
                <span>Sistem</span>
                <IconChevron open={systemOpen} />
              </button>
              {systemOpen && (
                <nav className="sidebarNav">
                  {systemMenu.map(renderMenuItem)}
                </nav>
              )}
            </div>
          </div>

          {/* ── Footer / User Profile ── */}
          <div className="sidebarFooter">
          <div className="footerUser">
              <div className="userAvatar">
                {user.username.charAt(0).toUpperCase()}
              </div>
              <div className="userInfo">
                <strong>{user.username}</strong>
                <span>{user.role}</span>
              </div>
            </div>
            <button
              aria-label="Sembunyikan sidebar"
              className="logoutBtn"
              onClick={() => setSidebar("hidden")}
              title="Sembunyikan sidebar"
              type="button"
            >
              <IconClose />
            </button>
            <button onClick={signOut} className="logoutBtn" title="Logout" type="button">
              <IconLogout />
            </button>
          </div>

          {/* ── Edge collapse toggle ── */}
          <button
            type="button"
            onClick={toggleSidebar}
            aria-pressed={sidebarCollapsed}
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="edgeToggle"
          >
            <svg
              width="12"
              height="12"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth={2.2}
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
              style={{
                transition: "transform 170ms ease",
                transform: sidebarCollapsed ? "rotate(180deg)" : "rotate(0deg)",
              }}
            >
              <polyline points="15 18 9 12 15 6" />
            </svg>
          </button>
        </aside>
      )}

      <main className="appContent">
        <header className="pageHeader">
          <button
            aria-label={sidebarHidden ? "Open navigation" : "Close navigation"}
            className="mobileMenuButton"
            onClick={() => setSidebar(sidebarHidden ? "expanded" : "hidden")}
            title={sidebarHidden ? "Open navigation" : "Close navigation"}
            type="button"
          >
            <IconSidebarToggle collapsed={sidebarHidden} />
          </button>
          <div className="pageHeaderTitle">
            <h1>{title}</h1>
            {subtitle && <p className="subtitle">{subtitle}</p>}
          </div>
          <div className="pageHeaderActions">
            <div className="appearanceControl">
              <button
                aria-expanded={appearanceOpen}
                aria-label="Change appearance"
                className="appearanceButton"
                onClick={() => setAppearanceOpen((current) => !current)}
                title="Change appearance"
                type="button"
              >
                <IconAppearance mode={themeMode} />
              </button>
              {appearanceOpen && (
                <div className="appearancePopover" role="menu">
                  <span className="appearanceLabel">Appearance</span>
                  {(["system", "light", "dark"] as ThemeMode[]).map((option) => (
                    <button
                      className={themeMode === option ? "appearanceOption active" : "appearanceOption"}
                      key={option}
                      onClick={() => {
                        setThemeMode(option);
                        setAppearanceOpen(false);
                      }}
                      role="menuitem"
                      type="button"
                    >
                      <span>{option === "system" ? "System" : option === "light" ? "Light" : "Dark"}</span>
                      {themeMode === option && <span aria-hidden="true">✓</span>}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div className="headerUser" title={`${user.username} · ${user.role}`}>
              <span className="userAvatar">{user.username.charAt(0).toUpperCase()}</span>
            </div>
          </div>
        </header>
        {children}
      </main>
    </div>
  );
}
