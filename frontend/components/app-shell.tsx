"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { AdminPermissionValue, AuthUser, logout } from "@/lib/api";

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

/* Rotation for the section chevron is owned by CSS (`.sectionChevronOpen`)
   so open/close motion stays in the design system, not in the icon. */
function IconChevron() {
  return (
    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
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

function IconMenu() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <line x1="4" y1="7" x2="20" y2="7" />
      <line x1="4" y1="12" x2="20" y2="12" />
      <line x1="4" y1="17" x2="20" y2="17" />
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

function IconAppearance({ mode }: { mode: "light" | "dark" }) {
  return <span aria-hidden="true">{mode === "light" ? "☾" : "☼"}</span>;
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
  /** Item is only shown to OWNER (used when an owner-only item sits in a shared section). */
  ownerOnly?: boolean;
  /** ADMIN needs this exact effective read permission. OWNER always bypasses. */
  permission?: AdminPermissionValue;
};

type NavSection = {
  key: string;
  /** Undefined label = headerless group (rendered directly, e.g. Overview). */
  label?: string;
  items: MenuItem[];
  /** Section is only shown to OWNER. */
  ownerOnly?: boolean;
  defaultOpen?: boolean;
};

type Props = {
  /* Nullable while page auth is still resolving. While null, the shell renders
     a stable navigation skeleton and hides auth-gated items so no fake role
     is ever implied. */
  user: AuthUser | null;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
};

type SidebarMode = "expanded" | "collapsed" | "hidden";
type ThemeMode = "light" | "dark";

const SIDEBAR_MODE_KEY = "viralinmas-sidebar-mode";
const THEME_KEY = "viralinmas-theme-mode";
const SIDEBAR_SCROLL_KEY = "viralinmas-sidebar-scroll";
const SIDEBAR_SECTIONS_KEY = "viralinmas-sidebar-sections";
const ACTIVE_ITEM_ATTR = "data-sidebar-active";
const MOBILE_QUERY = "(max-width: 800px)";

/* ── Component ─────────────────────────────────────────────────── */

export function AppShell({ user, title, subtitle, children }: Props) {
  const pathname = usePathname();
  const router = useRouter();
  const [sidebarMode, setSidebarMode] = useState<SidebarMode>("expanded");
  const [overlayOpen, setOverlayOpen] = useState(false);
  const [overlayMounted, setOverlayMounted] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [themeMode, setThemeMode] = useState<ThemeMode>("dark");
  const [resolvedTheme, setResolvedTheme] = useState<"light" | "dark">("dark");
  const [preferencesLoaded, setPreferencesLoaded] = useState(false);
  const [openSections, setOpenSections] = useState<Record<string, boolean>>({});
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const overlayUnmountTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const openAnimationFrame = useRef<number | null>(null);
  const sidebarScrollRef = useRef<HTMLDivElement | null>(null);
  const scrollSaveFrame = useRef<number | null>(null);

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
    if (savedTheme === "light" || savedTheme === "dark") {
      setThemeMode(savedTheme);
    } else if (savedTheme === "system") {
      const migratedTheme = window.matchMedia("(prefers-color-scheme: dark)").matches
        ? "dark"
        : "light";
      setThemeMode(migratedTheme);
      window.localStorage.setItem(THEME_KEY, migratedTheme);
    }

    /* Section open/close state survives route navigation so the sidebar keeps
       the same shape (and therefore the same scroll position meaning). */
    const savedSections = window.sessionStorage.getItem(SIDEBAR_SECTIONS_KEY);
    if (savedSections) {
      try {
        const parsed: unknown = JSON.parse(savedSections);
        if (parsed && typeof parsed === "object") {
          const normalized: Record<string, boolean> = {};
          for (const [key, value] of Object.entries(parsed as Record<string, unknown>)) {
            if (typeof value === "boolean") normalized[key] = value;
          }
          setOpenSections(normalized);
        }
      } catch {
        /* ignore malformed stored preference */
      }
    }

    setPreferencesLoaded(true);
  }, []);

  useEffect(() => {
    setResolvedTheme(themeMode);
  }, [themeMode]);

  /* Crossing the mobile breakpoint must not leave a drawer or a peek
     overlay stranded open in the other layout mode. */
  useEffect(() => {
    const media = window.matchMedia(MOBILE_QUERY);

    const handleBreakpointChange = () => {
      setMobileNavOpen(false);
      setOverlayOpen(false);
      setOverlayMounted(false);
    };

    if (typeof media.addEventListener === "function") {
      media.addEventListener("change", handleBreakpointChange);
      return () => media.removeEventListener("change", handleBreakpointChange);
    }

    media.addListener(handleBreakpointChange);
    return () => media.removeListener(handleBreakpointChange);
  }, []);

  /* Mobile drawer: Escape closes it and the page behind cannot scroll. */
  useEffect(() => {
    if (!mobileNavOpen) {
      return;
    }

    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobileNavOpen(false);
      }
    };

    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    window.addEventListener("keydown", handleKeyDown);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = previousOverflow;
    };
  }, [mobileNavOpen]);

  /* Navigating always dismisses the drawer. */
  useEffect(() => {
    setMobileNavOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!preferencesLoaded) {
      return;
    }

    window.localStorage.setItem(SIDEBAR_MODE_KEY, sidebarMode);
  }, [preferencesLoaded, sidebarMode]);

  useEffect(() => {
    if (!preferencesLoaded || (themeMode !== "light" && themeMode !== "dark")) {
      return;
    }

    window.localStorage.setItem(THEME_KEY, themeMode);
  }, [preferencesLoaded, themeMode]);

  /* Persist section open/close preferences for the tab session. */
  useEffect(() => {
    if (!preferencesLoaded) {
      return;
    }

    try {
      window.sessionStorage.setItem(SIDEBAR_SECTIONS_KEY, JSON.stringify(openSections));
    } catch {
      /* storage unavailable — sidebar still works, just without persistence */
    }
  }, [openSections, preferencesLoaded]);

  /* Role and permissions are display/visibility hints only. While identity is
     still loading no privileged behavior is implied. Backend authorization
     remains the security authority for every request. */
  const userRole = user?.role ?? null;
  const authPending = user === null;
  const userPermissions = new Set<AdminPermissionValue>(user?.permissions ?? []);
  const permissionKey = user?.permissions.join("|") ?? "";

  /* The sidebar owns its own scroll container. The shell remounts on every
     admin route change (each page renders its own AppShell), so the container
     scrollTop is persisted per tab and restored before paint. This is what
     keeps the active Payment menu from snapping back to the top after
     navigation. */
  useLayoutEffect(() => {
    const node = sidebarScrollRef.current;
    if (!node) {
      return;
    }

    let savedScroll: number | null = null;
    try {
      const raw = window.sessionStorage.getItem(SIDEBAR_SCROLL_KEY);
      if (raw !== null) {
        const parsed = Number(raw);
        if (Number.isFinite(parsed)) savedScroll = parsed;
      }
    } catch {
      savedScroll = null;
    }

    if (savedScroll !== null) {
      node.scrollTop = savedScroll;
    }

    /* Guarantee the active route is visible: after a refresh or a deep link
       (no saved position) it is scrolled in; after a normal navigation the
       restored position is only nudged when the active item sits outside the
       viewport, so we never aggressively jump the sidebar. */
    const active = node.querySelector<HTMLElement>(`[${ACTIVE_ITEM_ATTR}="true"]`);
    if (!active) {
      return;
    }

    const nodeRect = node.getBoundingClientRect();
    const activeRect = active.getBoundingClientRect();
    const overflowTop = activeRect.top - nodeRect.top;
    const overflowBottom = activeRect.bottom - nodeRect.bottom;

    if (overflowTop < 0) {
      node.scrollTop += overflowTop - 8;
    } else if (overflowBottom > 0) {
      node.scrollTop += overflowBottom + 8;
    }
  }, [pathname, sidebarMode, mobileNavOpen, userRole, permissionKey]);

  /* Save the sidebar scroll position (rAF-throttled) as the owner scrolls. */
  useEffect(() => {
    const node = sidebarScrollRef.current;
    if (!node) {
      return;
    }

    const handleScroll = () => {
      if (scrollSaveFrame.current !== null) {
        return;
      }

      scrollSaveFrame.current = requestAnimationFrame(() => {
        scrollSaveFrame.current = null;
        try {
          window.sessionStorage.setItem(SIDEBAR_SCROLL_KEY, String(node.scrollTop));
        } catch {
          /* storage unavailable */
        }
      });
    };

    node.addEventListener("scroll", handleScroll, { passive: true });
    return () => {
      node.removeEventListener("scroll", handleScroll);
      if (scrollSaveFrame.current !== null) {
        cancelAnimationFrame(scrollSaveFrame.current);
        scrollSaveFrame.current = null;
      }
    };
  }, [sidebarMode, mobileNavOpen]);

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
    { href: "/admin", label: "Dashboard Keseluruhan", icon: <IconDashboard />, permission: "dashboard.read" },
    { href: "/admin/analytics", label: "Revenue Analytics", icon: <IconChart />, permission: "analytics.read" },
  ];

  /* ── 3. Operasi (payment + commerce operations) ── */
  const operationsMenu: MenuItem[] = [
    { href: "/admin/payment", label: "Billing & Mutasi", icon: <IconCentralPayment />, badge: "VIP", badgeColor: "blue", permission: "payment.read" },
    { href: "/admin/payment/manual-sales", label: "Manual Sale", icon: <IconPackage />, permission: "payment.read" },
    { href: "/admin/payment/manual-claims", label: "Manual Claims", icon: <IconPackage />, permission: "payment.read" },
    { href: "/admin/payment/support", label: "Support & Klaim Manual", icon: <IconSupport />, permission: "support.read" },
    { href: "/admin/payment/membership-management", label: "Membership VIP", icon: <IconMembership />, permission: "payment.read" },
    { href: "/admin/payment/rejoin", label: "Rejoin Management", icon: <IconMembership />, permission: "payment.read" },
    { href: "/admin/orders", label: "Orders", icon: <IconCentralPayment />, permission: "commerce.read" },
    { href: "/admin/payments", label: "Payments", icon: <IconCentralPayment />, permission: "commerce.read" },
  ];

  /* ── 4. Manajemen (catalog, packages, promo, customer, talent) ── */
  const managementMenu: MenuItem[] = [
    { href: "/admin/payment/package-management", label: "Paket VIP", icon: <IconPackage />, permission: "payment.read" },
    { href: "/admin/payment/promos", label: "Promo Management", icon: <IconPackage />, permission: "payment.read" },
    { href: "/admin/customers", label: "Customers", icon: <IconMembership />, permission: "customers.read" },
    { href: "/admin/payment/talents", label: "Talent Payment Bot", icon: <IconMedia />, ownerOnly: true },
    { href: "/admin/products", label: "Products", icon: <IconStore />, permission: "catalog.read" },
    { href: "/admin/plans", label: "Plans & Capabilities", icon: <IconPackage />, permission: "catalog.read" },
    { href: "/admin/bot-instances", label: "Bot Instances", icon: <IconBot />, permission: "bot_instances.read" },
  ];

  /* ── 5. Bot & Telegram (bot engine) ── */
  const botEngineMenu: MenuItem[] = [
    { href: "/admin/bots", label: "Semua Bot Terdaftar", icon: <IconBot />, permission: "bots.read" },
    { href: "/admin/bots?type=media", label: "Bot Media", icon: <IconMedia />, badge: "Media", badgeColor: "blue", permission: "bots.read" },
    { href: "/admin/bots?type=menfess", label: "Bot Menfess", icon: <IconMenfess />, badge: "Token", badgeColor: "purple", permission: "bots.read" },
    { href: "/admin/bots?type=payment", label: "Bot Payment (VIP)", icon: <IconVipPayment />, badge: "VIP Group", badgeColor: "amber", permission: "bots.read" },
    { href: "/admin/telegram-actions", label: "Telegram Actions", icon: <IconTelegram />, ownerOnly: true },
    { href: "/admin/bot-blocklist", label: "Bot Blocklist", icon: <IconBlock />, ownerOnly: true },
  ];

  /* ── 6. Komunikasi (broadcast) ── */
  const communicationMenu: MenuItem[] = [
    { href: "/admin/payment/broadcast", label: "Broadcast Pembayaran", icon: <IconBroadcast />, permission: "payment.read" },
    { href: "/admin/payment/broadcast-jobs", label: "Antrean Broadcast", icon: <IconBroadcast />, permission: "payment.read" },
  ];

  /* ── 7. Konfigurasi (gateway, channel, VCS, audit) ── */
  const configurationMenu: MenuItem[] = [
    { href: "/admin/payment/vs-config", label: "Katalog Talent VCS", icon: <IconMedia />, ownerOnly: true },
    { href: "/admin/payment/channels", label: "Saluran Pembayaran (QRIS/E-Wallet)", icon: <IconChannel />, permission: "payment.read" },
    { href: "/admin/payment/settings", label: "Pengaturan Payment Bot", icon: <IconSettings />, permission: "payment.read" },
    { href: "/admin/payments/settings", label: "Metode Pembayaran WEB", icon: <IconSettings />, ownerOnly: true },
    { href: "/admin/sessions", label: "Keamanan Session", icon: <IconSettings /> },
    { href: "/admin/audit-logs", label: "Audit Log Aktivitas", icon: <IconLog />, permission: "audit.read" },
  ];

  /* ── 8. Multi-Project / Persiapan Project Lain ── */
  const otherProjectsMenu: MenuItem[] = [
    { href: "#", label: "+ Siapkan Project Baru", icon: <IconProjectFolder />, badge: "Baru", badgeColor: "blue", disabled: true },
    { href: "#", label: "Project Slot Alpha", icon: <IconStore />, badge: "Standby", badgeColor: "amber", disabled: true },
    { href: "#", label: "Project Slot Beta", icon: <IconStore />, badge: "Standby", badgeColor: "amber", disabled: true },
  ];

  /* Single source of truth for both rendering and the header breadcrumb. */
  const navSections: NavSection[] = [
    { key: "overview", items: overviewMenu },
    { key: "operations", label: "Operasi", items: operationsMenu, defaultOpen: true },
    { key: "management", label: "Manajemen", items: managementMenu, defaultOpen: true },
    { key: "bots", label: "Bot & Telegram", items: botEngineMenu, defaultOpen: true },
    { key: "communication", label: "Komunikasi", items: communicationMenu, defaultOpen: true },
    { key: "configuration", label: "Konfigurasi", items: configurationMenu, defaultOpen: true },
    { key: "projects", label: "Proyek Lain (Ekspansi)", items: otherProjectsMenu, defaultOpen: false },
  ];

  function canSeeItem(item: MenuItem): boolean {
    if (item.ownerOnly) {
      return userRole === "OWNER";
    }
    if (!item.permission) {
      return true;
    }
    return userRole === "OWNER" || userPermissions.has(item.permission);
  }

  /* During auth resolution auth-gated items are retained so they can render
     as neutral placeholders at their original index. After identity resolves,
     permission-scoped links disappear for ADMIN without the exact grant. */
  const visibleSections = navSections
    .filter((section) => !section.ownerOnly || userRole === "OWNER" || authPending)
    .map((section) => ({
      ...section,
      items: section.items.filter((item) => authPending || canSeeItem(item)),
    }))
    .filter((section) => section.items.length > 0);

  type DisplayEntry =
    | { kind: "item"; item: MenuItem }
    | { kind: "placeholder"; key: string };

  function displayItemsFor(section: NavSection): DisplayEntry[] {
    const entries: DisplayEntry[] = [];
    for (const item of section.items) {
      if (authPending && (item.ownerOnly || item.permission)) {
        entries.push({ kind: "placeholder", key: `auth-pending-${section.key}-${item.href}` });
        continue;
      }
      if (!canSeeItem(item)) {
        continue;
      }
      entries.push({ kind: "item", item });
    }
    return entries;
  }

  function renderAuthPlaceholder(key: string) {
    return (
      <div key={key} className="navItem navSkeleton" aria-hidden="true">
        <span className="navSkeletonBar" />
      </div>
    );
  }

  /* ── Active Route Matching (longest admin-prefix wins) ──
     Longest match keeps exactly one item active when routes nest, e.g.
     `/admin/payment/rejoin` no longer also lights up `/admin/payment`. */
  function matchesRoute(href: string) {
    if (href === "#" || href.includes("?")) return false;
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  const activeHref = (() => {
    if (authPending) return null;
    let best: string | null = null;

    for (const section of visibleSections) {
      for (const item of section.items) {
        if (!canSeeItem(item)) continue;
        if (!matchesRoute(item.href)) continue;
        if (!best || item.href.length > best.length) best = item.href;
      }
    }

    return best;
  })();

  const activeNavEntry = (() => {
    if (!activeHref) return null;

    for (const section of visibleSections) {
      const item = section.items.find((candidate) => candidate.href === activeHref);
      if (item) {
        return { sectionLabel: section.label, item };
      }
    }

    return null;
  })();

  function toggleSection(key: string, currentlyOpen: boolean) {
    setOpenSections((current) => ({ ...current, [key]: !currentlyOpen }));
  }

  function renderMenuItem(item: MenuItem) {
    const active = item.href === activeHref;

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
        aria-current={active ? "page" : undefined}
        title={sidebarCollapsed ? item.label : undefined}
        data-sidebar-active={active ? "true" : undefined}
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

  function renderSectionEntries(entries: DisplayEntry[]) {
    return entries.map((entry) =>
      entry.kind === "item" ? renderMenuItem(entry.item) : renderAuthPlaceholder(entry.key),
    );
  }

  function renderSections(ariaLabel: string) {
    return visibleSections.map((section) => {
      const entries = displayItemsFor(section);
      if (!section.label) {
        return (
          <nav key={section.key} className="sidebarNav" aria-label={ariaLabel}>
            {renderSectionEntries(entries)}
          </nav>
        );
      }

      const open = openSections[section.key] ?? section.defaultOpen ?? true;

      return (
        <div className="sidebarSection" key={section.key}>
          <button
            aria-expanded={open}
            className="sectionHeader"
            onClick={() => toggleSection(section.key, open)}
            type="button"
          >
            <span>{section.label}</span>
            <span
              aria-hidden="true"
              className={open ? "sectionChevron sectionChevronOpen" : "sectionChevron"}
            >
              <IconChevron />
            </span>
          </button>
          {open && (
            <nav className="sidebarNav" aria-label={section.label}>
              {renderSectionEntries(entries)}
            </nav>
          )}
        </div>
      );
    });
  }

  function renderBrand() {
    return (
      <div className="sidebarBrand">
        <div className="brandLogo">
          <span className="brandIcon">V</span>
          <div>
            <strong>VIRALINMAS</strong>
            <span className="brandSub">Owner Control Panel</span>
          </div>
          <button
            aria-label="Tutup navigasi"
            className="sidebarMobileClose"
            onClick={() => setMobileNavOpen(false)}
            title="Tutup navigasi"
            type="button"
          >
            <IconClose />
          </button>
        </div>
      </div>
    );
  }

  function renderFooter() {
    const avatarLetter = user ? user.username.charAt(0).toUpperCase() : "…";

    return (
      <div className="sidebarFooter">
        <div className="footerUser">
          <div className="userAvatar" aria-hidden="true">{avatarLetter}</div>
          <div className="userInfo">
            {user ? (
              <>
                <strong>{user.username}</strong>
                <span>{user.role}</span>
              </>
            ) : (
              <>
                <strong className="userSkeleton" aria-hidden="true">Memuat…</strong>
                <span aria-hidden="true">…</span>
              </>
            )}
          </div>
        </div>
        <button
          aria-label="Sembunyikan sidebar"
          className="logoutBtn sidebarHideAction"
          onClick={() => setSidebar("hidden")}
          title="Sembunyikan sidebar"
          type="button"
        >
          <IconClose />
        </button>
        <button aria-label="Logout" onClick={signOut} className="logoutBtn" title="Logout" type="button">
          <IconLogout />
        </button>
      </div>
    );
  }

  return (
    <div
      className={`${appLayoutClassName} ${resolvedTheme === "dark" ? "themeDark" : "themeLight"} appLayout--ops`}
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

            <div className="sidebarScroll">{renderSections("Navigation overlay")}</div>
            {renderFooter()}
          </aside>
        </>
      )}

      {mobileNavOpen && (
        <button
          aria-label="Tutup navigasi"
          className="overlayBackdrop overlayBackdropOpen"
          onClick={() => setMobileNavOpen(false)}
          type="button"
        />
      )}

      {(!sidebarHidden || mobileNavOpen) && (
        <aside
          aria-label="Navigasi utama"
          className={mobileNavOpen ? "sidebar sidebarMobileOpen" : "sidebar"}
        >
          {renderBrand()}
          <div className="sidebarScroll" ref={sidebarScrollRef}>{renderSections("Navigasi utama")}</div>
          {renderFooter()}

          {/* ── Edge collapse toggle (desktop only) ── */}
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
            aria-expanded={mobileNavOpen}
            aria-label="Buka navigasi"
            className="mobileMenuButton"
            onClick={() => setMobileNavOpen((current) => !current)}
            title="Buka navigasi"
            type="button"
          >
            <IconMenu />
          </button>

          <button
            aria-label={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            className="sidebarToggleButton"
            onClick={toggleSidebar}
            title={sidebarCollapsed ? "Expand sidebar" : "Collapse sidebar"}
            type="button"
          >
            <IconSidebarToggle collapsed={sidebarCollapsed} />
          </button>

          <span className="headerDivider" aria-hidden="true" />

          <div className="pageHeaderTitle">
            <nav className="breadcrumb" aria-label="Breadcrumb">
              {activeNavEntry?.sectionLabel && (
                <>
                  <span className="breadcrumbSection">{activeNavEntry.sectionLabel}</span>
                  <span className="breadcrumbSeparator" aria-hidden="true">
                    /
                  </span>
                </>
              )}
              <h1 className="breadcrumbCurrent">{title}</h1>
            </nav>
          </div>

          <div className="pageHeaderActions">
            <div className="themeControl">
              <button
                aria-label={themeMode === "light" ? "Switch to dark mode" : "Switch to light mode"}
                className="appearanceButton"
                onClick={() => setThemeMode(themeMode === "light" ? "dark" : "light")}
                title={themeMode === "light" ? "Switch to dark mode" : "Switch to light mode"}
                type="button"
              >
                <IconAppearance mode={themeMode} />
              </button>
            </div>
            <div className="headerUser" title={user ? `${user.username} · ${user.role}` : "Memuat identitas..."}>
              {user ? (
                <>
                  <span className="userAvatar">{user.username.charAt(0).toUpperCase()}</span>
                  <span className="headerUserName">
                    <strong>{user.username}</strong>
                    <small>{user.role}</small>
                  </span>
                </>
              ) : (
                <>
                  <span className="userAvatar" aria-hidden="true">…</span>
                  <span className="headerUserName" aria-hidden="true">
                    <strong className="userSkeleton">Memuat…</strong>
                    <small>…</small>
                  </span>
                </>
              )}
            </div>
          </div>
        </header>

        <div className="pageBody">
          {subtitle && (
            <div className="pageIntro">
              <p className="subtitle">{subtitle}</p>
            </div>
          )}
          {children}
        </div>
      </main>
    </div>
  );
}
