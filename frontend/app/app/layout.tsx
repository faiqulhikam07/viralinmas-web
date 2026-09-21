export const metadata = {
  title: "Portal Customer — VIRALINMAS",
  description: "Portal customer untuk melihat ringkasan, pesanan, dan pembayaran",
};

export default function CustomerLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <>
      <style>{`
        .customerAppLayout {
          display: flex;
          align-items: stretch;
          min-height: 100vh;
          width: 100%;
          background: var(--background);
          color: var(--foreground);
          font-size: 0.875rem;
        }

        .customerSidebar {
          position: sticky;
          top: 0;
          display: flex;
          flex-direction: column;
          flex-shrink: 0;
          width: 16rem;
          height: 100vh;
          background: var(--sidebar);
          color: var(--sidebar-foreground);
          border-right: 1px solid var(--sidebar-border);
        }

        .customerSidebarCollapsed {
          width: 4rem;
        }

        .customerSidebarCollapsed .customerSidebarBrand > div,
        .customerSidebarCollapsed .customerNavLabel,
        .customerSidebarCollapsed .customerFooterUser {
          display: none;
        }

        .customerSidebarCollapsed .customerSidebarBrand,
        .customerSidebarCollapsed .customerNavItem,
        .customerSidebarCollapsed .customerSidebarFooter {
          justify-content: center;
        }

        .customerSidebarBrand {
          display: flex;
          align-items: center;
          gap: 0.5rem;
          min-height: var(--header-height, 3.5rem);
          padding: 0 0.75rem;
          border-bottom: 1px solid var(--sidebar-border);
          position: relative;
        }

        .customerBrandIcon {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          width: 2rem;
          height: 2rem;
          flex-shrink: 0;
          border-radius: var(--radius-md, 0.625rem);
          background: var(--sidebar-primary);
          color: var(--sidebar-primary-foreground);
          font-size: 0.875rem;
          font-weight: 600;
        }

        .customerBrandSub {
          color: color-mix(in oklab, var(--sidebar-foreground) 55%, transparent);
          font-size: 0.75rem;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }

        .customerSidebarToggle {
          border-color: transparent;
          background: transparent;
          color: var(--sidebar-foreground);
          box-shadow: none;
          cursor: pointer;
          padding: 4px;
          margin-left: auto;
          display: flex;
          align-items: center;
          justify-content: center;
        }

        .customerSidebarToggle:hover {
          background: var(--sidebar-accent);
        }

        .customerSidebarNav {
          display: flex;
          flex-direction: column;
          gap: 2px;
          padding: 0.125rem 0;
          flex: 1;
          min-height: 0;
          overflow-y: auto;
        }

        .customerNavItem {
          display: flex;
          align-items: center;
          gap: 0.5rem;
          height: 2rem;
          padding: 0 0.5rem;
          border-radius: var(--radius-md, 0.625rem);
          color: var(--sidebar-foreground);
          font-size: 0.875rem;
          text-decoration: none;
          transition: background-color 120ms ease, color 120ms ease;
        }

        .customerNavItem:hover {
          background: var(--sidebar-accent);
          color: var(--sidebar-accent-foreground);
        }

        .customerNavItemActive {
          background: var(--sidebar-accent);
          color: var(--sidebar-accent-foreground);
          font-weight: 500;
        }

        .customerNavIcon {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          flex-shrink: 0;
        }

        .customerNavLabel {
          flex: 1;
          min-width: 0;
          overflow: hidden;
          text-overflow: ellipsis;
          white-space: nowrap;
        }

        .customerSidebarFooter {
          display: flex;
          align-items: center;
          gap: 0.5rem;
          padding: 0.5rem;
          border-top: 1px solid var(--sidebar-border);
        }

        .customerFooterUser {
          display: flex;
          align-items: center;
          gap: 0.5rem;
          min-width: 0;
          flex: 1;
        }

        .customerUserAvatar {
          display: inline-flex;
          align-items: center;
          justify-content: center;
          width: 2rem;
          height: 2rem;
          flex-shrink: 0;
          border-radius: var(--radius-sm, 0.375rem);
          background: var(--primary);
          color: var(--primary-foreground);
          font-size: 0.75rem;
          font-weight: 600;
        }

        .customerUserInfo {
          display: flex;
          flex-direction: column;
          min-width: 0;
        }

        .customerUserInfo strong {
          font-size: 0.75rem;
          font-weight: 500;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }

        .customerUserInfo small {
          color: var(--muted-foreground);
          font-size: 0.65rem;
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }

        .customerLogoutBtn {
          border-color: transparent;
          background: transparent;
          color: var(--foreground);
          box-shadow: none;
          cursor: pointer;
          padding: 4px;
          align-items: center;
          justify-content: center;
        }

        .customerLogoutBtn:hover {
          background: var(--muted);
        }

        .customerContent {
          flex: 1;
          min-width: 0;
          display: flex;
          flex-direction: column;
        }

        .customerHeader {
          display: flex;
          align-items: center;
          gap: 0.75rem;
          min-height: var(--header-height, 3.5rem);
          padding: 0 1.5rem;
          border-bottom: 1px solid var(--border);
        }

        .customerMobileMenuBtn {
          display: none;
          border-color: transparent;
          background: transparent;
          color: var(--foreground);
          box-shadow: none;
          cursor: pointer;
          padding: 4px;
          align-items: center;
          justify-content: center;
        }

        .customerMobileBackdrop {
          display: none;
        }

        .customerHeaderTitle {
          font-size: 0.875rem;
          font-weight: 500;
        }

        .customerBody {
          flex: 1;
          padding: 1.5rem;
          max-width: 90rem;
          width: 100%;
        }

        @media (max-width: 800px) {
          .customerSidebar {
            position: fixed;
            left: 0;
            top: 0;
            z-index: 50;
            width: min(18rem, 86vw);
            transform: translateX(-100%);
            transition: transform 200ms ease;
          }

          .customerSidebarMobileOpen {
            transform: translateX(0);
          }

          .customerSidebarCollapsed .customerSidebarBrand > div {
            display: block;
          }

          .customerSidebarCollapsed .customerNavLabel {
            display: inline;
          }

          .customerSidebarCollapsed .customerFooterUser {
            display: flex;
          }

          .customerSidebarCollapsed .customerSidebarBrand,
          .customerSidebarCollapsed .customerNavItem,
          .customerSidebarCollapsed .customerSidebarFooter {
            justify-content: flex-start;
          }

          .customerMobileMenuBtn {
            display: inline-flex;
          }

          .customerMobileBackdrop {
            display: block;
            position: fixed;
            inset: 0;
            z-index: 45;
            padding: 0;
            border: 0;
            border-radius: 0;
            background: rgb(0 0 0 / 48%);
          }

          .customerBody {
            padding: 1rem;
          }
        }
      `}</style>
      {children}
    </>
  );
}
