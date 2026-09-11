"use client";

import { ReactNode, useEffect, useRef, useState } from "react";
import { PreviewThemeSwitcher, usePreviewTheme } from "./preview-theme";
import interactionStyles from "./preview-shell-interactions.module.css";
import styles from "./preview-shell.module.css";

type IconName =
  | "overview"
  | "transactions"
  | "packages"
  | "promos"
  | "members"
  | "library"
  | "categories"
  | "autopost"
  | "broadcast"
  | "support"
  | "telegram"
  | "audit"
  | "settings"
  | "chevron"
  | "panel"
  | "menu"
  | "search"
  | "bell"
  | "sun"
  | "pin"
  | "close";

function Icon({ name, size = 16 }: { name: IconName; size?: number }) {
  const common = {
    width: size,
    height: size,
    viewBox: "0 0 24 24",
    fill: "none",
    stroke: "currentColor",
    strokeWidth: 1.8,
    strokeLinecap: "round" as const,
    strokeLinejoin: "round" as const,
    "aria-hidden": true,
  };

  const paths: Record<IconName, ReactNode> = {
    overview: <><rect x="3" y="3" width="7" height="8" rx="1" /><rect x="14" y="3" width="7" height="5" rx="1" /><rect x="14" y="12" width="7" height="9" rx="1" /><rect x="3" y="15" width="7" height="6" rx="1" /></>,
    transactions: <><path d="M5 19V9" /><path d="M12 19V5" /><path d="M19 19v-7" /><path d="M3 19h18" /></>,
    packages: <><path d="m12 3 8 4.5v9L12 21l-8-4.5v-9L12 3Z" /><path d="m4.5 7.8 7.5 4.3 7.5-4.3" /><path d="M12 12.1V21" /></>,
    promos: <><path d="m20.5 13.5-7 7a2 2 0 0 1-2.8 0l-7.2-7.2a2 2 0 0 1 0-2.8l7-7h6.2l4 4v6Z" /><circle cx="13.5" cy="7.5" r="1" /></>,
    members: <><circle cx="9" cy="8" r="3" /><path d="M3.5 20a5.5 5.5 0 0 1 11 0" /><path d="M16 11a3 3 0 0 0 0-6" /><path d="M17 15a5 5 0 0 1 3.5 5" /></>,
    library: <><rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="8.5" cy="9" r="1.3" /><path d="m4 17 5-5 3.5 3.5 2.5-2.5 5 5" /></>,
    categories: <><path d="M4 6h16" /><path d="M4 12h10" /><path d="M4 18h16" /><circle cx="18" cy="12" r="2" /></>,
    autopost: <><path d="M4 7.5A2.5 2.5 0 0 1 6.5 5h11A2.5 2.5 0 0 1 20 7.5v7a2.5 2.5 0 0 1-2.5 2.5h-7L6 20v-3.2a2.5 2.5 0 0 1-2-2.3Z" /><path d="m10 9 5 2.5-5 2.5V9Z" /></>,
    broadcast: <><path d="M5 9h3l5-4v14l-5-4H5a2 2 0 0 1-2-2v-2a2 2 0 0 1 2-2Z" /><path d="M17 9a4 4 0 0 1 0 6" /><path d="M19 6a8 8 0 0 1 0 12" /></>,
    support: <><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3h11A2.5 2.5 0 0 1 20 5.5v8a2.5 2.5 0 0 1-2.5 2.5H11l-4.5 4v-4H6.5A2.5 2.5 0 0 1 4 13.5v-8Z" /><path d="M8 9h8M8 12h5" /></>,
    telegram: <><path d="m21 4-3 16-6-5-3 3 .5-5L4 11l17-7Z" /><path d="m9.5 13 8-6" /></>,
    audit: <><path d="M7 3h8l4 4v14H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2Z" /><path d="M15 3v5h4M9 12h6M9 16h6" /></>,
    settings: <><circle cx="12" cy="12" r="3" /><path d="M19.4 15a1.6 1.6 0 0 0 .3 1.8l.1.1-2 2-.1-.1a1.6 1.6 0 0 0-1.8-.3 1.6 1.6 0 0 0-1 1.5v.1h-2.8V20a1.6 1.6 0 0 0-1-1.5 1.6 1.6 0 0 0-1.8.3l-.1.1-2-2 .1-.1A1.6 1.6 0 0 0 7.6 15a1.6 1.6 0 0 0-1.5-1H6v-2.8h.1a1.6 1.6 0 0 0 1.5-1 1.6 1.6 0 0 0-.3-1.8l-.1-.1 2-2 .1.1a1.6 1.6 0 0 0 1.8.3 1.6 1.6 0 0 0 1-1.5V5h2.8v.1a1.6 1.6 0 0 0 1 1.5 1.6 1.6 0 0 0 1.8-.3l.1-.1 2 2-.1.1a1.6 1.6 0 0 0-.3 1.8 1.6 1.6 0 0 0 1.5 1h.1V14h-.1a1.6 1.6 0 0 0-1.5 1Z" /></>,
    chevron: <path d="m6 9 6 6 6-6" />,
    panel: <><rect x="3" y="4" width="18" height="16" rx="2" /><path d="M9 4v16M14 9l3 3-3 3" /></>,
    menu: <><path d="M4 7h16M4 12h16M4 17h16" /></>,
    search: <><circle cx="10.8" cy="10.8" r="6.8" /><path d="m16 16 4.5 4.5" /></>,
    bell: <><path d="M18 9a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9ZM10 21h4" /></>,
    sun: <><circle cx="12" cy="12" r="4" /><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></>,
    pin: <><path d="m15 4 5 5-3 1-3 5-5-5 5-3 1-3Z" /><path d="m9 15-5 5M12 12l-3-3" /></>,
    close: <><path d="M5 5l14 14M19 5 5 19" /></>,
  };

  return <svg {...common}>{paths[name]}</svg>;
}

type NavSection = {
  label: string;
  items: { label: string; icon: IconName; badge?: string }[];
};

const navigation: NavSection[] = [
  { label: "Overview", items: [{ label: "Overview", icon: "overview" }] },
  { label: "Payment", items: [{ label: "Transactions", icon: "transactions" }, { label: "Packages", icon: "packages" }, { label: "Promos", icon: "promos" }, { label: "Members", icon: "members" }] },
  { label: "Media", items: [{ label: "Library", icon: "library" }, { label: "Categories", icon: "categories" }, { label: "Auto Post", icon: "autopost" }] },
  { label: "Operations", items: [{ label: "Broadcast", icon: "broadcast" }, { label: "Support", icon: "support", badge: "3" }, { label: "Telegram Actions", icon: "telegram" }] },
  { label: "System", items: [{ label: "Audit Log", icon: "audit" }, { label: "Settings", icon: "settings" }] },
];

export type SidebarMode = "expanded" | "collapsed" | "hidden";

const SIDEBAR_KEY = "viralinmas-design-preview-sidebar";

export function PreviewShell({
  children,
  title,
  action,
}: {
  children: ReactNode;
  title: string;
  action?: ReactNode;
}) {
  const { mode, resolvedTheme, setMode } = usePreviewTheme();
  const [sidebarMode, setSidebarMode] = useState<SidebarMode>("expanded");
  const [overlayOpen, setOverlayOpen] = useState(false);
  const [overlayMounted, setOverlayMounted] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [activeItem, setActiveItem] = useState("Overview");
  const closeTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const overlayUnmountTimer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const openAnimationFrame = useRef<number | null>(null);

  useEffect(() => {
    const saved = window.localStorage.getItem(SIDEBAR_KEY);
    if (saved === "expanded" || saved === "collapsed" || saved === "hidden") {
      setSidebarMode(saved);
    }
  }, []);

  useEffect(() => {
    const desktop = window.matchMedia("(min-width: 821px)");
    const closeMobileDrawer = (event: MediaQueryListEvent) => {
      if (event.matches) {
        setMobileOpen(false);
      }
    };

    desktop.addEventListener("change", closeMobileDrawer);
    return () => desktop.removeEventListener("change", closeMobileDrawer);
  }, []);

  useEffect(() => {
    const closeTransientSidebar = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOverlayOpen(false);
        if (overlayUnmountTimer.current) {
          clearTimeout(overlayUnmountTimer.current);
        }
        const exitDelay = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 20 : 190;
        overlayUnmountTimer.current = setTimeout(() => {
          setOverlayMounted(false);
          overlayUnmountTimer.current = null;
        }, exitDelay);
        setMobileOpen(false);
      }
    };

    window.addEventListener("keydown", closeTransientSidebar);
    return () => window.removeEventListener("keydown", closeTransientSidebar);
  }, []);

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
    window.localStorage.setItem(SIDEBAR_KEY, next);
    setSidebarMode(next);
    setOverlayOpen(false);
    setOverlayMounted(false);
    setMobileOpen(false);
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

  function renderSidebar(overlay = false, mobileDrawer = false) {
    const isCollapsed = sidebarMode === "collapsed" && !overlay && !mobileDrawer;
    const showLabels = overlay || mobileDrawer || !isCollapsed;

    return (
      <aside
        aria-label={overlay ? "Temporary sidebar overlay" : "Sidebar navigation"}
        className={`${styles.sidebar} ${interactionStyles.sidebarBase} ${overlay ? `${interactionStyles.overlaySidebar} ${overlayOpen ? interactionStyles.overlayOpen : ""}` : sidebarMode === "expanded" ? styles.sidebarExpanded : styles.sidebarCollapsed} ${mobileOpen ? `${styles.mobileOpen} ${interactionStyles.drawerOpen}` : ""}`}
        onMouseEnter={overlay ? openPeek : undefined}
        onMouseLeave={overlay ? schedulePeekClose : undefined}
      >
        <div className={`${styles.sidebarBrand} ${isCollapsed ? interactionStyles.sidebarBrandCollapsed : ""}`}>
          <div className={styles.brandMark}>V</div>
          {showLabels && (
            <div className={styles.brandCopy}>
              <strong>VIRALINMAS</strong>
              <span>Owner Control Panel</span>
            </div>
          )}

          <div className={interactionStyles.sidebarActions}>
            {overlay ? (
              <>
                <button
                  aria-label="Pin sidebar"
                  className={interactionStyles.sidebarAction}
                  onClick={() => setSidebar("expanded")}
                  title="Pin sidebar"
                  type="button"
                >
                  <Icon name="pin" size={14} />
                </button>
                <button
                  aria-label="Close sidebar"
                  className={interactionStyles.sidebarAction}
                  onClick={closePeek}
                  title="Close sidebar"
                  type="button"
                >
                  <Icon name="close" size={14} />
                </button>
              </>
            ) : (
              <>
                <button
                  aria-label={sidebarMode === "expanded" ? "Collapse sidebar" : "Expand sidebar"}
                  className={interactionStyles.sidebarAction}
                  onClick={() => setSidebar(sidebarMode === "expanded" ? "collapsed" : "expanded")}
                  title={sidebarMode === "expanded" ? "Collapse sidebar" : "Expand sidebar"}
                  type="button"
                >
                  <Icon name="panel" size={16} />
                </button>
                <button
                  aria-label="Hide sidebar"
                  className={interactionStyles.sidebarAction}
                  onClick={() => setSidebar("hidden")}
                  title="Hide sidebar"
                  type="button"
                >
                  <Icon name="close" size={14} />
                </button>
              </>
            )}
          </div>
        </div>

        <nav className={styles.navigation} aria-label="Preview navigation">
          {navigation.map((section) => (
            <div className={styles.navSection} key={section.label}>
              {showLabels && <div className={styles.navSectionLabel}>{section.label}</div>}
              {section.items.map((item) => (
                <button
                  aria-label={item.label}
                  className={activeItem === item.label ? styles.navItemActive : styles.navItem}
                  key={item.label}
                  onClick={() => {
                    setActiveItem(item.label);
                    setMobileOpen(false);
                    if (overlay) {
                      closePeek();
                    }
                  }}
                  title={isCollapsed ? item.label : undefined}
                  type="button"
                >
                  <span className={styles.navIcon}>
                    <Icon name={item.icon} />
                  </span>
                  {showLabels && <span className={styles.navText}>{item.label}</span>}
                  {item.badge && showLabels && <span className={styles.navBadge}>{item.badge}</span>}
                </button>
              ))}
            </div>
          ))}
        </nav>

        <div className={styles.sidebarBottom}>
          <div className={styles.appearanceBlock}>
            {showLabels && <div className={styles.navSectionLabel}><Icon name="sun" size={13} /> Appearance</div>}
            <PreviewThemeSwitcher mode={mode} setMode={setMode} />
          </div>

          {showLabels && (
            <div className={styles.sidebarModes} aria-label="Sidebar preview mode">
              {(["expanded", "collapsed", "hidden"] as SidebarMode[]).map((option) => (
                <button
                  aria-label={`Switch sidebar to ${option}`}
                  className={sidebarMode === option ? styles.modeActive : styles.modeButton}
                  key={option}
                  onClick={() => setSidebar(option)}
                  title={`Sidebar ${option}`}
                  type="button"
                >
                  {option === "expanded" ? "Full" : option === "collapsed" ? "Rail" : "Peek"}
                </button>
              ))}
            </div>
          )}

          <div className={styles.profileRow}>
            <span className={styles.profileAvatar}>FH</span>
            {showLabels && (
              <>
                <span className={styles.profileText}>
                  <strong>Faiqul Hikam</strong>
                  <small>Owner</small>
                </span>
                <span className={styles.profileMore}>•••</span>
              </>
            )}
          </div>
        </div>
      </aside>
    );
  }

  const themeClass = resolvedTheme === "dark" ? styles.themeDark : styles.themeLight;
  const showPermanentSidebar = sidebarMode !== "hidden";
  const showOverlay = sidebarMode === "hidden" && overlayMounted;

  return (
    <div className={`${styles.shell} ${interactionStyles[sidebarMode]} ${themeClass}`} data-sidebar={sidebarMode}>
      {sidebarMode === "hidden" && (
        <button
          aria-label="Open sidebar"
          aria-expanded={overlayOpen}
          className={`${styles.peekTrigger} ${interactionStyles.peekTrigger} ${overlayMounted ? interactionStyles.peekTriggerSuppressed : ""}`}
          onClick={openPeek}
          onMouseEnter={openPeek}
          onMouseLeave={schedulePeekClose}
          title="Open sidebar"
          type="button"
        >
          <span />
        </button>
      )}

      {(showPermanentSidebar || mobileOpen) && renderSidebar(false, mobileOpen)}
      {showOverlay && (
        <button
          aria-label="Close temporary sidebar"
          className={`${interactionStyles.overlayBackdrop} ${overlayOpen ? interactionStyles.overlayBackdropOpen : ""} ${resolvedTheme === "dark" ? interactionStyles.overlayBackdropDark : ""}`}
          onClick={closePeek}
          type="button"
        />
      )}
      {showOverlay && renderSidebar(true)}

      {mobileOpen && (
        <button
          aria-label="Close navigation"
          className={`${styles.mobileScrim} ${interactionStyles.mobileScrim}`}
          onClick={() => setMobileOpen(false)}
          type="button"
        />
      )}

      <main className={styles.main}>
        <header className={styles.topbar}>
          <button
            aria-label="Open navigation"
            className={`${styles.mobileMenu} ${interactionStyles.mobileMenu}`}
            onClick={() => {
              setOverlayOpen(false);
              setOverlayMounted(false);
              setMobileOpen(true);
            }}
            type="button"
          >
            <Icon name="menu" size={18} />
          </button>
          <div className={styles.breadcrumb}>
            <span>Workspace</span>
            <span className={styles.breadcrumbSlash}>/</span>
            <strong>{title}</strong>
          </div>
          <div className={styles.topbarActions}>
            <button aria-label="Search" className={styles.topIcon} type="button">
              <Icon name="search" size={16} />
            </button>
            <button aria-label="Notifications" className={styles.topIcon} type="button">
              <Icon name="bell" size={16} />
              <i />
            </button>
            {action}
          </div>
        </header>
        <div className={styles.content}>{children}</div>
      </main>
    </div>
  );
}
