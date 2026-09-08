"use client";

import Link from "next/link";
import {
  usePathname,
  useRouter,
} from "next/navigation";

import {
  AuthUser,
  logout,
} from "@/lib/api";


type Props = {
  user: AuthUser;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
};


export function AppShell({
  user,
  title,
  subtitle,
  children,
}: Props) {
  const pathname =
    usePathname();

  const router =
    useRouter();


  async function signOut() {
    await logout();

    router.replace(
      "/login"
    );
  }


  const menu = [
    {
      href: "/",
      label: "Dashboard",
    },

    {
      href: "/analytics",
      label: "Revenue Analytics",
    },

    {
      href: "/bots",
      label: "Bot Management",
    },

    ...(user.role === "OWNER"
      ? [
          {
            href: "/admins",
            label:
              "Admin Management",
          },
        ]
      : []),

    {
      href: "/audit-logs",
      label: "Audit Log",
    },

    {
      href: "/payment",
      label: "Payment",
    },

    {
      href: "/payment/support",
      label: "Support Inbox",
    },

    ...(user.role === "OWNER"
      ? [
          {
            href:
              "/payment/package-management",
            label:
              "Package Management",
          },

          {
            href:
              "/payment/membership-management",
            label:
              "Membership Management",
          },

          {
            href:
              "/payment/settings",
            label:
              "Payment Settings",
          },

          {
            href:
              "/payment/channels",
            label:
              "Payment Channels",
          },

          {
            href:
              "/payment/broadcast",
            label:
              "Broadcast",
          },

          {
            href:
              "/payment/broadcast-jobs",
            label:
              "Broadcast Jobs",
          },

          {
            href:
              "/payment/vs-config",
            label:
              "VS Config",
          },

          {
            href:
              "/telegram-actions",
            label:
              "Telegram Actions",
          },

          {
            href:
              "/bot-blocklist",
            label:
              "Bot Blocklist",
          },
        ]
      : []),
  ];


  function isActive(
    href: string
  ) {
    if (
      href === "/"
    ) {
      return (
        pathname === "/"
      );
    }

    if (
      href === "/payment"
    ) {
      return (
        pathname.startsWith(
          "/payment"
        ) &&
        !pathname.startsWith(
          "/payment/support"
        ) &&
        !pathname.startsWith(
          "/payment/package-management"
        ) &&
        !pathname.startsWith(
          "/payment/membership-management"
        ) &&
        !pathname.startsWith(
          "/payment/vs-config"
        ) &&
        !pathname.startsWith(
          "/payment/settings"
        ) &&
        !pathname.startsWith(
          "/payment/channels"
        ) &&
        !pathname.startsWith(
          "/payment/broadcast"
        ) &&
        !pathname.startsWith(
          "/payment/broadcast-jobs"
        )
      );
    }

    if (
      href === "/payment/broadcast"
    ) {
      return (
        pathname.startsWith(
          "/payment/broadcast"
        ) &&
        !pathname.startsWith(
          "/payment/broadcast-jobs"
        )
      );
    }

    return pathname.startsWith(
      href
    );
  }


  return (
    <div className="appLayout">
      <aside className="sidebar">
        <div className="sidebarBrand">
          <p>
            VIRALINMAS
          </p>

          <strong>
            Web Management
          </strong>
        </div>


        <nav className="sidebarNav">
          {menu.map(
            (item) => (
              <Link
                key={
                  item.href
                }
                href={
                  item.href
                }
                className={
                  isActive(
                    item.href
                  )
                    ? "navItem active"
                    : "navItem"
                }
              >
                {
                  item.label
                }
              </Link>
            )
          )}


          <span className="navItem disabled">
            Settings

            <small>
              Coming later
            </small>
          </span>
        </nav>


        <div className="sidebarFooter">
          <div>
            <strong>
              {
                user.username
              }
            </strong>

            <span>
              {
                user.role
              }
            </span>
          </div>

          <button
            onClick={
              signOut
            }
          >
            Logout
          </button>
        </div>
      </aside>


      <main className="appContent">
        <header className="pageHeader">
          <div>
            <p className="brand">
              VIRALINMAS
            </p>

            <h1>
              {title}
            </h1>

            {subtitle && (
              <p className="subtitle">
                {
                  subtitle
                }
              </p>
            )}
          </div>
        </header>

        {children}
      </main>
    </div>
  );
}