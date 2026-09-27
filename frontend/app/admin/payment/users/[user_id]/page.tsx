"use client";

import Link from "next/link";
import {
  useEffect,
  useState,
} from "react";
import {
  useParams,
  useRouter,
} from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import {
  PersonalInviteLink,
  getPaymentPersonalLinks,
} from "@/lib/payment-personal-links";
import {
  TelegramAction,
  getTelegramActions,
} from "@/lib/telegram-actions";
import {
  BotBlockStatus,
  getBotBlockStatus,
} from "@/lib/bot-blocklist";
import {
  AuditLog,
  AuthUser,
  MemberLink,
  PaymentMembership,
  PaymentTransaction,
  PaymentUser,
  VipEntitlement,
  VipPackage,
  getAuditLogs,
  getMe,
  getPaymentEntitlements,
  getPaymentMemberLinks,
  getPaymentMembership,
  getPaymentPackages,
  getPaymentTransactions,
  getPaymentUser,
} from "@/lib/api";

function rupiah(value: number | null) {
  if (value === null) return "-";

  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}

function dateTime(value: string | null) {
  if (!value) return "-";

  return new Date(value).toLocaleString(
    "id-ID"
  );
}

export default function PaymentUserDetailPage() {
  const params = useParams();
  const router = useRouter();

  const userId = Number(
    params.user_id
  );

  const [admin, setAdmin] =
    useState<AuthUser | null>(null);

  const [paymentUser, setPaymentUser] =
    useState<PaymentUser | null>(null);

  const [transactions, setTransactions] =
    useState<PaymentTransaction[]>([]);

  const [entitlements, setEntitlements] =
    useState<VipEntitlement[]>([]);

  const [links, setLinks] =
    useState<MemberLink[]>([]);

  const [packages, setPackages] =
    useState<VipPackage[]>([]);

  const [membership, setMembership] =
    useState<PaymentMembership | null>(null);

  const [blockStatus, setBlockStatus] =
    useState<BotBlockStatus | null>(null);

  const [personalLinks, setPersonalLinks] =
    useState<PersonalInviteLink[]>([]);

  const [telegramActions, setTelegramActions] =
    useState<TelegramAction[]>([]);

  const [telegramActionsTotal, setTelegramActionsTotal] =
    useState(0);

  const [userAuditLogs, setUserAuditLogs] =
    useState<AuditLog[]>([]);

  const [auditError, setAuditError] =
    useState("");

  const [
    ownerModuleError,
    setOwnerModuleError,
  ] = useState("");

  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;

    if (
      !Number.isInteger(userId) ||
      userId <= 0
    ) {
      router.replace("/admin/payment");
      return;
    }

    async function loadPage() {
      setError("");
      setAuditError("");
      setOwnerModuleError("");

      try {
        const me = await getMe();

        if (cancelled) return;

        setAdmin(me.data);

        // Core read-side:
        // OWNER dan ADMIN boleh membaca.
        const [
          userData,
          transactionData,
          entitlementData,
          linkData,
          packageData,
        ] = await Promise.all([
          getPaymentUser(userId),

          getPaymentTransactions({
            userId,
            page: 1,
            limit: 50,
          }),

          getPaymentEntitlements({
            userId,
            page: 1,
            limit: 50,
          }),

          getPaymentMemberLinks({
            userId,
            page: 1,
            limit: 50,
          }),

          getPaymentPackages(),
        ]);

        if (cancelled) return;

        setPaymentUser(
          userData.data
        );

        setTransactions(
          transactionData.data
        );

        setEntitlements(
          entitlementData.data
        );

        setLinks(
          linkData.data
        );

        setPackages(
          packageData.data
        );

        // Audit adalah optional read module.
        const [auditResult] =
          await Promise.allSettled([
            getAuditLogs(userId),
          ]);

        if (cancelled) return;

        if (
          auditResult.status ===
          "fulfilled"
        ) {
          setUserAuditLogs(
            auditResult.value.data
          );
        } else {
          setAuditError(
            "Riwayat audit gagal dimuat."
          );
        }

        // Semua modul di bawah hanya OWNER.
        if (
          me.data.role !==
          "OWNER"
        ) {
          return;
        }

        const [
          membershipResult,
          personalLinksResult,
          telegramActionsResult,
          blockStatusResult,
        ] = await Promise.allSettled([
          getPaymentMembership(
            userId
          ),

          getPaymentPersonalLinks(
            userId,
            true
          ),

          getTelegramActions({
            userId:
              String(userId),
            page: 1,
            pageSize: 20,
          }),

          getBotBlockStatus(
            userId
          ),
        ]);

        if (cancelled) return;

        const failedModules:
          string[] = [];

        if (
          membershipResult.status ===
          "fulfilled"
        ) {
          setMembership(
            membershipResult.value.data
          );
        } else {
          failedModules.push(
            "membership"
          );
        }

        if (
          personalLinksResult.status ===
          "fulfilled"
        ) {
          setPersonalLinks(
            personalLinksResult.value.data
          );
        } else {
          failedModules.push(
            "personal link"
          );
        }

        if (
          telegramActionsResult.status ===
          "fulfilled"
        ) {
          setTelegramActions(
            telegramActionsResult
              .value.data.items
          );

          setTelegramActionsTotal(
            telegramActionsResult
              .value.data.total
          );
        } else {
          failedModules.push(
            "Telegram Action"
          );
        }

        if (
          blockStatusResult.status ===
          "fulfilled"
        ) {
          setBlockStatus(
            blockStatusResult.value.data
          );
        } else {
          failedModules.push(
            "blocklist"
          );
        }

        if (
          failedModules.length > 0
        ) {
          setOwnerModuleError(
            `Sebagian modul OWNER gagal dimuat: ${failedModules.join(
              ", "
            )}.`
          );
        }
      } catch (e) {
        if (cancelled) return;

        setError(
          e instanceof Error
            ? e.message
            : "Gagal memuat user."
        );
      }
    }

    loadPage();

    return () => {
      cancelled = true;
    };
  }, [router, userId]);

  if (!admin || !paymentUser) {
    return (
      <AppShell
        user={admin}
        title="Payment User"
        subtitle={`Telegram User ID ${userId}`}
      >
        {error && (
          <div className="errorBox">
            {error}
          </div>
        )}
        <AdminContentLoading label="Payment User" rows={4} />
      </AppShell>
    );
  }

  const packageNameMap = new Map(
    packages.map((pkg) => [pkg.id, pkg.nama])
  );

  return (
    <AppShell
      user={admin}
      title={
        paymentUser.first_name ??
        "Payment User"
      }
      subtitle={`Telegram User ID ${paymentUser.user_id}`}
    >
      <section className="card">
        <p className="eyebrow">
          USER PROFILE
        </p>

        <h2>Informasi User</h2>

        <div className="moduleList">
          <div className="moduleRow">
            <span>User ID</span>
            <strong>
              {paymentUser.user_id}
            </strong>
          </div>

          <div className="moduleRow">
            <span>Username</span>
            <strong>
              {paymentUser.username
                ? `@${paymentUser.username.replace(
                    "@",
                    ""
                  )}`
                : "-"}
            </strong>
          </div>

          <div className="moduleRow">
            <span>Join</span>
            <strong>
              {dateTime(
                paymentUser.join_date
              )}
            </strong>
          </div>

          <div className="moduleRow">
            <span>Last Active</span>
            <strong>
              {dateTime(
                paymentUser.last_active
              )}
            </strong>
          </div>
        </div>
      </section>

      {admin.role === "ADMIN" && (
        <section className="card dashboardSection">
          <p className="eyebrow">
            READ ONLY
          </p>

          <h2>OWNER Controls</h2>

          <p className="muted">
            Anda login sebagai ADMIN.
            Data Payment tetap dapat dibaca,
            tetapi membership mutation,
            blocklist, personal invite link,
            dan Telegram Action hanya
            tersedia untuk OWNER.
          </p>
        </section>
      )}

      {ownerModuleError && (
        <section className="card dashboardSection">
          <p className="eyebrow">
            OWNER MODULE WARNING
          </p>

          <p className="muted">
            {ownerModuleError}
          </p>
        </section>
      )}

      {auditError && (
        <section className="card dashboardSection">
          <p className="eyebrow">
            AUDIT WARNING
          </p>

          <p className="muted">
            {auditError}
          </p>
        </section>
      )}

      {membership && (
        <section className="card dashboardSection">
          <p className="eyebrow">
            ACCESS CONTROL
          </p>

          <h2>Membership Control</h2>

          <div className="statsGrid">
            <div className="statCard">
              <span>Active Entitlements</span>
              <strong>
                {membership.entitlements_active}
              </strong>
            </div>

            <div className="statCard">
              <span>Total Entitlements</span>
              <strong>
                {membership.entitlements_total}
              </strong>
            </div>

            <div className="statCard">
              <span>Active Member Links</span>
              <strong>
                {membership.member_links_active}
              </strong>
            </div>

            <div className="statCard">
              <span>Packages</span>
              <strong>
                {membership.package_ids.length}
              </strong>
            </div>
          </div>

          <div
            style={{
              marginTop: "18px",
              display: "flex",
              gap: "10px",
              flexWrap: "wrap",
            }}
          >
            <Link
              href={`/admin/payment/membership-management?user_id=${userId}`}
              className="secondaryButton"
            >
              Kelola Revoke / Restore
            </Link>

            <Link
              href="/admin/payment/rejoin"
              className="secondaryButton"
            >
              Rejoin Requests
            </Link>

            <Link
              href={`/admin/payment/manual-sales?user_id=${userId}`}
              className="secondaryButton"
            >
              Manual Sale
            </Link>
          </div>
        </section>
      )}

      {blockStatus && (
        <section className="card dashboardSection">
          <p className="eyebrow">
            BOT ACCESS
          </p>

          <h2>Payment Bot Access</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <span>Status</span>

              <span
                className={`pill ${
                  blockStatus.is_blocked
                    ? "offline"
                    : "online"
                }`}
              >
                {blockStatus.is_blocked
                  ? "BLOCKED"
                  : "ALLOWED"}
              </span>
            </div>

            <div className="moduleRow">
              <span>Blocklist Record</span>
              <strong>
                {blockStatus.record_exists
                  ? "Ada"
                  : "Belum ada"}
              </strong>
            </div>

            {blockStatus.record && (
              <div className="moduleRow">
                <span>Reason</span>
                <strong>
                  {blockStatus.record.reason}
                </strong>
              </div>
            )}
          </div>

          <div style={{ marginTop: "18px" }}>
            <Link
              href={`/admin/bot-blocklist?user_id=${userId}`}
              className="secondaryButton"
            >
              {blockStatus.is_blocked
                ? "Kelola / Unblock User"
                : "Kelola / Block User"}
            </Link>
          </div>
        </section>
      )}

      {admin.role === "OWNER" && (
        <section className="card dashboardSection">
          <p className="eyebrow">
            PERSONAL INVITE LINKS
          </p>

          <h2>Link Akses Personal</h2>

          <div className="moduleList">
            {personalLinks.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  Belum ada personal invite link.
                </span>
              </div>
            )}

            {personalLinks.map((item) => (
              <div
                className="moduleRow"
                key={item.id}
              >
                <div>
                  <strong>
                    {item.telegram_name ??
                      `Package #${item.package_id}`}
                  </strong>

                  <span>
                    Package {item.package_id}
                    {" ? "}
                    {item.creates_join_request
                      ? "Join Request"
                      : "Direct Invite"}
                  </span>

                  <span>
                    Dibuat: {dateTime(item.created_at)}
                  </span>

                  <span>
                    Terakhir dipakai:{" "}
                    {dateTime(item.last_used_at)}
                  </span>
                </div>

                <div className="botActions">
                  <span
                    className={`pill ${
                      item.is_retired
                        ? "offline"
                        : "online"
                    }`}
                  >
                    {item.is_retired
                      ? "RETIRED"
                      : "ACTIVE"}
                  </span>

                  {!item.is_retired && (
                    <a
                      href={item.invite_link}
                      target="_blank"
                      rel="noreferrer"
                      className="secondaryButton smallButton"
                    >
                      Buka Link
                    </a>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>


      )}

      {admin.role === "OWNER" && (
        <section className="card dashboardSection">
          <p className="eyebrow">
            TELEGRAM ACTION HISTORY
          </p>

          <h2>Aksi Telegram User</h2>

          <div className="moduleList">
            {telegramActions.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  Belum ada Telegram Action.
                </span>
              </div>
            )}

            {telegramActions
              .slice(0, 10)
              .map((action) => (
                <div
                  className="moduleRow"
                  key={action.id}
                >
                  <div>
                    <strong>
                      {action.membership_action ??
                        action.action_type}
                    </strong>

                    <span>
                      {action.package_name ??
                        (action.package_id
                          ? `Package #${action.package_id}`
                          : "Tanpa package")}
                    </span>

                    <span>
                      {dateTime(action.created_at)}
                    </span>
                  </div>

                  <div className="botActions">
                    <span
                      className={`pill ${
                        action.status === "completed"
                          ? "online"
                          : action.status === "failed"
                          ? "offline"
                          : "degraded"
                      }`}
                    >
                      {action.status}
                    </span>

                    <Link
                      href={`/admin/telegram-actions/${action.id}`}
                      className="secondaryButton smallButton"
                    >
                      Detail
                    </Link>
                  </div>
                </div>
              ))}
          </div>

          {telegramActionsTotal > 0 && (
            <div style={{ marginTop: "12px" }}>
              <span className="muted">
                Menampilkan{" "}
                {Math.min(
                  10,
                  telegramActions.length
                )}{" "}
                dari {telegramActionsTotal}{" "}
                action
              </span>
            </div>
          )}

          <div style={{ marginTop: "18px" }}>
            <Link
              href={`/admin/telegram-actions?user_id=${userId}`}
              className="secondaryButton"
            >
              Buka Telegram Actions
            </Link>
          </div>
        </section>


      )}

      <section className="card dashboardSection">
        <p className="eyebrow">
          USER AUDIT HISTORY
        </p>

        <h2>Riwayat Aksi Admin</h2>

        <div className="moduleList">
          {userAuditLogs.length === 0 && (
            <div className="moduleRow">
              <span className="muted">
                Belum ada audit log untuk user ini.
              </span>
            </div>
          )}

          {userAuditLogs
            .slice(0, 10)
            .map((log) => (
              <div
                className="moduleRow"
                key={log.id}
              >
                <div>
                  <strong>
                    {log.action}
                  </strong>

                  <span>
                    {log.description ?? "-"}
                  </span>

                  <span>
                    {dateTime(log.created_at)}
                  </span>
                </div>
              </div>
            ))}
        </div>

        {userAuditLogs.length > 0 && (
          <div style={{ marginTop: "12px" }}>
            <span className="muted">
              Menampilkan{" "}
              {Math.min(
                10,
                userAuditLogs.length
              )}{" "}
              dari {userAuditLogs.length}{" "}
              aktivitas yang dimuat
            </span>
          </div>
        )}

        <div style={{ marginTop: "18px" }}>
          <Link
            href={`/admin/audit-logs?user_id=${userId}`}
            className="secondaryButton"
          >
            Buka Semua Audit Log
          </Link>
        </div>
      </section>


      <section className="card dashboardSection">
        <p className="eyebrow">
          TRANSACTIONS
        </p>

        <h2>
          Histori Transaksi
        </h2>

        <div className="moduleList">
          {transactions.length === 0 && (
            <div className="moduleRow">
              <span className="muted">
                Belum ada transaksi.
              </span>
            </div>
          )}

          {transactions.map(
            (transaction) => (
              <div
                className="moduleRow"
                key={transaction.id}
              >
                <div>
                  <strong>
                    {transaction.transaction_code ??
                      `Transaction #${transaction.id}`}
                  </strong>

                  <span>
                    {transaction.package_label ??
                      "-"}{" "}
                    ·{" "}
                    {rupiah(
                      transaction.harga_bayar
                    )}
                  </span>
                </div>

                <Link
                  href={`/admin/payment/transactions/${transaction.id}`}
                  className="secondaryButton smallButton"
                >
                  Detail
                </Link>
              </div>
            )
          )}
        </div>
      </section>

      <section className="grid dashboardSection">
        <section className="card">
          <p className="eyebrow">
            ENTITLEMENTS
          </p>

          <h2>Hak Akses</h2>

          <div className="moduleList">
            {entitlements.length === 0 && (
              <div className="moduleRow">
                <span className="muted">
                  Belum ada entitlement.
                </span>
              </div>
            )}

            {entitlements.map(
              (item) => {
                const displayStatus = item.is_expired
                  ? "expired"
                  : item.status;

                const pkgName =
                  packageNameMap.get(
                    item.package_id
                  );

                return (
                  <div
                    className="moduleRow"
                    key={item.id}
                  >
                    <div>
                      <strong>
                        {pkgName ??
                          `Package #${item.package_id}`}
                      </strong>

                      <span>
                        {item.source}
                      </span>
                    </div>

                    <span
                      className={`pill ${
                        displayStatus ===
                        "active"
                          ? "online"
                          : "offline"
                      }`}
                    >
                      {displayStatus}
                    </span>
                  </div>
                );
              }
            )}
          </div>
        </section>

        <section className="card">
          <p className="eyebrow">
            MEMBER LINKS
          </p>

          <h2>Provisioning</h2>

          <div className="moduleList">
            {links.map((link) => (
              <div
                className="moduleRow"
                key={link.id}
              >
                <div>
                  <strong>
                    {link.group_name ??
                      `Link #${link.id}`}
                  </strong>

                  <span>
                    {link.package_id != null
                      ? (packageNameMap.get(
                          link.package_id
                        ) ??
                        `Package #${link.package_id}`)
                      : "Package -"}
                  </span>
                </div>

                <span
                  className={`pill ${
                    link.status === "Aktif"
                      ? "online"
                      : "offline"
                  }`}
                >
                  {link.status ??
                    "unknown"}
                </span>
              </div>
            ))}
          </div>
        </section>
      </section>

      <div style={{ marginTop: "20px" }}>
        <Link
          href="/admin/payment"
          className="secondaryButton"
        >
          Kembali ke Payment
        </Link>
      </div>
    </AppShell>
  );
}