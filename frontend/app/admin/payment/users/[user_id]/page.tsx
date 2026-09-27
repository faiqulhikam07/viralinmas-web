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

function transactionStatusClass(
  status: string | null
) {
  if (status === "success") {
    return "online";
  }

  if (status === "failed" || status === "expired") {
    return "offline";
  }

  return "degraded";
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

  const displayName =
    paymentUser.first_name ??
    "Payment User";

  const displayUsername =
    paymentUser.username
      ? `@${paymentUser.username.replace(
          "@",
          ""
        )}`
      : null;

  // Counter view tetap mengikuti sumber yang sudah dimuat:
  // membership (OWNER) adalah angka otoritatif, daftar detail
  // hanyacadang untuk role yang tidak punya modul membership.
  const activeEntitlementCount =
    membership?.entitlements_active ??
    entitlements.filter(
      (item) =>
        item.is_active &&
        !item.is_expired
    ).length;

  const totalEntitlementCount =
    membership?.entitlements_total ??
    entitlements.length;

  const activeMemberLinkCount =
    membership?.member_links_active ??
    links.filter(
      (link) =>
        link.status === "Aktif"
    ).length;

  const packageCount =
    membership?.package_ids.length ??
    new Set(
      entitlements.map(
        (item) => item.package_id
      )
    ).size;

  const visibleTelegramActions =
    telegramActions.slice(0, 10);

  const visibleAuditLogs =
    userAuditLogs.slice(0, 10);

  const noAccessAtAll =
    activeEntitlementCount === 0 &&
    activeMemberLinkCount === 0;

  return (
    <AppShell
      user={admin}
      title={displayName}
      subtitle={`Telegram User ID ${paymentUser.user_id}`}
    >
      {error && (
        <div
          className="errorBox"
          role="alert"
        >
          {error}
        </div>
      )}


      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">
            PAYMENT / USER
          </p>

          <h1 className="breakable">
            {displayName}
          </h1>

          <p className="muted">
            {displayUsername
              ? `${displayUsername} · `
              : ""}
            Telegram User ID{" "}
            <span className="mono">
              {paymentUser.user_id}
            </span>
          </p>
        </div>

        <div className="pageHeaderActions">
          <Link
            href="/admin/payment"
            className="secondaryButton smallButton"
          >
            Kembali ke Payment
          </Link>
        </div>
      </section>


      <section className="inlineStats">
        <div
          className={
            activeEntitlementCount > 0
              ? "inlineStat isSuccess"
              : "inlineStat isDanger"
          }
        >
          <span>
            Entitlement Aktif
          </span>

          <strong>
            {activeEntitlementCount}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Total Entitlement
          </span>

          <strong>
            {totalEntitlementCount}
          </strong>
        </div>

        <div
          className={
            activeMemberLinkCount > 0
              ? "inlineStat isSuccess"
              : "inlineStat"
          }
        >
          <span>
            Member Link Aktif
          </span>

          <strong>
            {activeMemberLinkCount}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Paket Terpakai
          </span>

          <strong>
            {packageCount}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Transaksi
          </span>

          <strong>
            {transactions.length}
          </strong>
        </div>

        {blockStatus && (
          <div
            className={
              blockStatus.is_blocked
                ? "inlineStat isDanger"
                : "inlineStat isInfo"
            }
          >
            <span>
              Bot Access
            </span>

            <strong>
              {blockStatus.is_blocked
                ? "BLOCKED"
                : "ALLOWED"}
            </strong>
          </div>
        )}
      </section>


      {noAccessAtAll && (
        <div className="noteBox warning">
          <strong>
            Belum ada akses aktif
          </strong>

          <p>
            User ini tidak memiliki entitlement aktif
            maupun member link aktif. Transaksi, rejoin
            request, atau manual sale mungkin perlu
            diperiksa sebelum user diberi akses.
          </p>
        </div>
      )}


      {admin.role === "ADMIN" && (
        <div className="noteBox info">
          <strong>
            Mode baca — ADMIN
          </strong>

          <p>
            Anda login sebagai ADMIN. Data Payment
            tetap dapat dibaca, tetapi membership
            mutation, blocklist, personal invite
            link, dan Telegram Action hanya tersedia
            untuk OWNER.
          </p>
        </div>
      )}


      {ownerModuleError && (
        <div className="noteBox warning">
          <strong>
            Modul OWNER belum lengkap
          </strong>

          <p>
            {ownerModuleError}
          </p>
        </div>
      )}


      {auditError && (
        <div className="noteBox warning">
          <strong>
            Riwayat audit gagal dimuat
          </strong>

          <p>
            {auditError}
          </p>
        </div>
      )}


      <section className="opsSplit">
        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                USER PROFILE
              </p>

              <h2>
                Identitas
              </h2>
            </div>
          </div>

          <div className="moduleList">
            <div className="moduleRow">
              <span>
                Telegram User ID
              </span>

              <strong className="mono">
                {paymentUser.user_id}
              </strong>
            </div>

            <div className="moduleRow">
              <span>
                Nama
              </span>

              <strong className="breakable">
                {displayName}
              </strong>
            </div>

            <div className="moduleRow">
              <span>
                Username
              </span>

              {displayUsername ? (
                <strong className="mono breakable">
                  {displayUsername}
                </strong>
              ) : (
                <span className="muted">
                  -
                </span>
              )}
            </div>

            <div className="moduleRow">
              <span>
                Join
              </span>

              <strong className="muted">
                {dateTime(
                  paymentUser.join_date
                )}
              </strong>
            </div>

            <div className="moduleRow">
              <span>
                Last Active
              </span>

              <strong className="muted">
                {dateTime(
                  paymentUser.last_active
                )}
              </strong>
            </div>
          </div>
        </section>


        {membership && (
          <section className="card cardDense">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  ACCESS CONTROL
                </p>

                <h2>
                  Membership Control
                </h2>
              </div>

              <span className="panelMeta">
                {membership.package_ids.length} paket
              </span>
            </div>

            <div className="moduleList">
              <div className="moduleRow">
                <span>
                  Entitlement
                </span>

                <strong>
                  {membership.entitlements_active}{" "}
                  <span className="muted">
                    /{" "}
                    {membership.entitlements_total} total
                  </span>
                </strong>
              </div>

              <div className="moduleRow">
                <span>
                  Member Link
                </span>

                <strong>
                  {membership.member_links_active}{" "}
                  <span className="muted">
                    /{" "}
                    {membership.member_links_total}{" "}
                    total
                  </span>
                </strong>
              </div>

              <div className="moduleRow">
                <span>
                  Paket
                </span>

                <strong className="breakable">
                  {membership.package_ids.length
                    ? membership.package_ids
                        .map(
                          (pkgId) =>
                            packageNameMap.get(
                              pkgId
                            ) ??
                            `#${pkgId}`
                        )
                        .join(", ")
                    : "-"}
                </strong>
              </div>
            </div>

            <div className="formActions">
              <Link
                href={`/admin/payment/membership-management?user_id=${userId}`}
                className="secondaryButton smallButton"
              >
                Kelola Revoke / Restore
              </Link>

              <Link
                href="/admin/payment/rejoin"
                className="secondaryButton smallButton"
              >
                Rejoin Requests
              </Link>

              <Link
                href={`/admin/payment/manual-sales?user_id=${userId}`}
                className="secondaryButton smallButton"
              >
                Manual Sale
              </Link>
            </div>
          </section>
        )}


        {blockStatus && (
          <section className="card cardDense">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  BOT ACCESS
                </p>

                <h2>
                  Payment Bot Access
                </h2>
              </div>

              <span
                className={
                  `pill tableBadge ${
                    blockStatus.is_blocked
                      ? "offline"
                      : "online"
                  }`
                }
              >
                {blockStatus.is_blocked
                  ? "BLOCKED"
                  : "ALLOWED"}
              </span>
            </div>

            <div className="moduleList">
              <div className="moduleRow">
                <span>
                  Blocklist Record
                </span>

                <strong>
                  {blockStatus.record_exists
                    ? "Ada"
                    : "Belum ada"}
                </strong>
              </div>

              {blockStatus.record && (
                <div className="moduleRow">
                  <span>
                    Reason
                  </span>

                  <strong className="breakable">
                    {blockStatus.record.reason}
                  </strong>
                </div>
              )}
            </div>

            <div className="formActions">
              <Link
                href={`/admin/bot-blocklist?user_id=${userId}`}
                className="secondaryButton smallButton"
              >
                {blockStatus.is_blocked
                  ? "Kelola / Unblock User"
                  : "Kelola / Block User"}
              </Link>
            </div>
          </section>
        )}
      </section>


      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                ENTITLEMENTS
              </p>

              <h2>
                Hak Akses
              </h2>
            </div>
          </div>

          <div className="tableToolbarRight">
            <span className="panelMeta">
              {activeEntitlementCount} aktif /{" "}
              {totalEntitlementCount} total
            </span>
          </div>
        </div>

        <div className="dataTableWrap">
          <table className="dataTable">
            <thead>
              <tr>
                <th>
                  Paket
                </th>

                <th>
                  Source
                </th>

                <th>
                  Status
                </th>

                <th>
                  Expires
                </th>

                <th>
                  Dibuat
                </th>
              </tr>
            </thead>

            <tbody>
              {entitlements.length === 0 && (
                <tr>
                  <td colSpan={5}>
                    <div className="emptyState">
                      <strong>
                        Belum ada
                        entitlement.
                      </strong>

                      <span>
                        User ini belum pernah
                        menerima hak akses paket.
                      </span>
                    </div>
                  </td>
                </tr>
              )}

              {entitlements.map(
                (item) => {
                  const displayStatus =
                    item.is_expired
                      ? "expired"
                      : item.status;

                  const pkgName =
                    packageNameMap.get(
                      item.package_id
                    );

                  return (
                    <tr
                      className={
                        displayStatus ===
                        "active"
                          ? undefined
                          : "isQuiet"
                      }
                      key={item.id}
                    >
                      <td>
                        <strong className="breakable">
                          {pkgName ??
                            `Package #${item.package_id}`}
                        </strong>

                        <small className="mono">
                          Package #
                          {item.package_id}
                          {item.source_ref
                            ? ` · ${item.source_ref}`
                            : ""}
                        </small>
                      </td>

                      <td>
                        <span className="breakable">
                          {item.source}
                        </span>
                      </td>

                      <td>
                        <span
                          className={
                            `pill tableBadge ${
                              displayStatus ===
                              "active"
                                ? "online"
                                : "offline"
                            }`
                          }
                        >
                          {displayStatus}
                        </span>
                      </td>

                      <td className="muted">
                        {item.expires_at ? (
                          <span className="breakable">
                            {dateTime(
                              item.expires_at
                            )}
                          </span>
                        ) : (
                          "-"
                        )}
                      </td>

                      <td className="muted">
                        {dateTime(
                          item.created_at
                        )}
                      </td>
                    </tr>
                  );
                }
              )}
            </tbody>
          </table>
        </div>
      </section>


      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                MEMBER LINKS
              </p>

              <h2>
                Provisioning
              </h2>
            </div>
          </div>

          <div className="tableToolbarRight">
            <span className="panelMeta">
              {activeMemberLinkCount} aktif /{" "}
              {links.length} dimuat
            </span>
          </div>
        </div>

        <div className="dataTableWrap">
          <table className="dataTable">
            <thead>
              <tr>
                <th>
                  Group
                </th>

                <th>
                  Paket
                </th>

                <th>
                  Identitas
                </th>

                <th>
                  Status
                </th>

                <th>
                  Transaksi
                </th>
              </tr>
            </thead>

            <tbody>
              {links.length === 0 && (
                <tr>
                  <td colSpan={5}>
                    <div className="emptyState">
                      <strong>
                        Belum ada member
                        link.
                      </strong>

                      <span>
                        Tidak ada grup Telegram
                        yang terhubung ke user
                        ini.
                      </span>
                    </div>
                  </td>
                </tr>
              )}

              {links.map((link) => (
                <tr
                  className={
                    link.status === "Aktif"
                      ? undefined
                      : "isQuiet"
                  }
                  key={link.id}
                >
                  <td>
                    <strong className="breakable">
                      {link.group_name ??
                        `Link #${link.id}`}
                    </strong>

                    <small>
                      Dibuat {dateTime(link.join_date)}
                    </small>
                  </td>

                  <td>
                    <span className="breakable">
                      {link.package_id !=
                      null
                        ? (packageNameMap.get(
                            link.package_id
                          ) ??
                          `Package #${link.package_id}`)
                        : "Package -"}
                    </span>
                  </td>

                  <td>
                    <div className="valueStack isStart">
                      {link.username && (
                        <span className="mono breakable">
                          {link.username}
                        </span>
                      )}

                      <span className="mono breakable">
                        {link.chat_id ??
                          "-"}
                      </span>
                    </div>
                  </td>

                  <td>
                    <span
                      className={
                        `pill tableBadge ${
                          link.status === "Aktif"
                            ? "online"
                            : "offline"
                        }`
                      }
                    >
                      {link.status ??
                        "unknown"}
                    </span>
                  </td>

                  <td>
                    {link.transaction_code ? (
                      <span className="mono breakable">
                        {link.transaction_code}
                      </span>
                    ) : (
                      <span className="muted">
                        -
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>


      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                TRANSACTIONS
              </p>

              <h2>
                Histori Transaksi
              </h2>
            </div>
          </div>

          <div className="tableToolbarRight">
            <span className="panelMeta">
              {transactions.length} transaksi
              dimuat
            </span>
          </div>
        </div>

        <div className="dataTableWrap">
          <table className="dataTable">
            <thead>
              <tr>
                <th>
                  Kode
                </th>

                <th>
                  Paket
                </th>

                <th data-align="right">
                  Nominal
                </th>

                <th>
                  Status
                </th>

                <th>
                  Dibuat
                </th>

                <th>
                  Aksi
                </th>
              </tr>
            </thead>

            <tbody>
              {transactions.length === 0 && (
                <tr>
                  <td colSpan={6}>
                    <div className="emptyState">
                      <strong>
                        Belum ada transaksi.
                      </strong>

                      <span>
                        Tidak ada pembayaran
                        tercatat untuk user ini.
                      </span>
                    </div>
                  </td>
                </tr>
              )}

              {transactions.map(
                (transaction) => (
                  <tr key={transaction.id}>
                    <td>
                      <strong className="mono breakable">
                        {transaction.transaction_code ??
                          `Transaction #${transaction.id}`}
                      </strong>

                      <small className="mono">
                        {transaction.source ??
                          "-"}
                      </small>
                    </td>

                    <td>
                      <span className="breakable">
                        {transaction.package_label ??
                          "-"}
                      </span>
                    </td>

                    <td
                      data-align="right"
                      className="mono"
                    >
                      {rupiah(
                        transaction.harga_bayar
                      )}
                    </td>

                    <td>
                      <span
                        className={
                          `pill tableBadge ${transactionStatusClass(
                            transaction.status
                          )}`
                        }
                      >
                        {transaction.status ??
                          "-"}
                      </span>
                    </td>

                    <td className="muted">
                      {dateTime(
                        transaction.created_at
                      )}
                    </td>

                    <td>
                      <div className="botActions">
                        <Link
                          href={`/admin/payment/transactions/${transaction.id}`}
                          className="secondaryButton smallButton"
                        >
                          Detail
                        </Link>
                      </div>
                    </td>
                  </tr>
                )
              )}
            </tbody>
          </table>
        </div>
      </section>


      {admin.role === "OWNER" && (
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  PERSONAL INVITE LINKS
                </p>

                <h2>
                  Link Akses Personal
                </h2>
              </div>
            </div>

            <div className="tableToolbarRight">
              <span className="panelMeta">
                {personalLinks.length} link
              </span>
            </div>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>
                    Nama
                  </th>

                  <th>
                    Paket
                  </th>

                  <th>
                    Mode
                  </th>

                  <th>
                    Status
                  </th>

                  <th>
                    Dipakai
                  </th>

                  <th>
                    Aksi
                  </th>
                </tr>
              </thead>

              <tbody>
                {personalLinks.length === 0 && (
                  <tr>
                    <td colSpan={6}>
                      <div className="emptyState">
                        <strong>
                          Belum ada personal
                          invite link.
                        </strong>

                        <span>
                          Link personal dibuat
                          dari halaman Rejoin
                          atau manual sales.
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {personalLinks.map(
                  (item) => (
                    <tr
                      className={
                        item.is_retired
                          ? "isQuiet"
                          : undefined
                      }
                      key={item.id}
                    >
                      <td>
                        <strong className="breakable">
                          {item.telegram_name ??
                            `Package #${item.package_id}`}
                        </strong>

                        <small>
                          Dibuat {dateTime(item.created_at)}
                        </small>
                      </td>

                      <td>
                        <span className="breakable">
                          {packageNameMap.get(
                            item.package_id
                          ) ??
                            `Package #${item.package_id}`}
                        </span>
                      </td>

                      <td>
                        <span className="breakable">
                          {item.creates_join_request
                            ? "Join Request"
                            : "Direct Invite"}
                        </span>
                      </td>

                      <td>
                        <span
                          className={
                            `pill tableBadge ${
                              item.is_retired
                                ? "offline"
                                : "online"
                            }`
                          }
                        >
                          {item.is_retired
                            ? "RETIRED"
                            : "ACTIVE"}
                        </span>
                      </td>

                      <td className="muted">
                        {dateTime(
                          item.last_used_at
                        )}
                      </td>

                      <td>
                        <div className="botActions">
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
                      </td>
                    </tr>
                  )
                )}
              </tbody>
            </table>
          </div>
        </section>
      )}


      {admin.role === "OWNER" && (
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">
                  TELEGRAM ACTION HISTORY
                </p>

                <h2>
                  Aksi Telegram User
                </h2>
              </div>
            </div>

            <div className="tableToolbarRight">
              <span className="panelMeta">
                {visibleTelegramActions.length} dari{" "}
                {telegramActionsTotal} action
              </span>
            </div>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>
                    Aksi
                  </th>

                  <th>
                    Paket
                  </th>

                  <th>
                    Status
                  </th>

                  <th>
                    Dibuat
                  </th>

                  <th>
                    Aksi
                  </th>
                </tr>
              </thead>

              <tbody>
                {visibleTelegramActions.length ===
                  0 && (
                  <tr>
                    <td colSpan={5}>
                      <div className="emptyState">
                        <strong>
                          Belum ada Telegram
                          Action.
                        </strong>

                        <span>
                          Tidak ada job Telegram
                          yang dijalankan untuk
                          user ini.
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {visibleTelegramActions.map(
                  (action) => (
                    <tr
                      className={
                        action.status ===
                        "completed"
                          ? "isQuiet"
                          : undefined
                      }
                      key={action.id}
                    >
                      <td>
                        <strong className="breakable">
                          {action.membership_action ??
                            action.action_type}
                        </strong>

                        <small className="mono">
                          Action #{action.id}
                        </small>
                      </td>

                      <td>
                        <span className="breakable">
                          {action.package_name ??
                            (action.package_id
                              ? `Package #${action.package_id}`
                              : "Tanpa package")}
                        </span>
                      </td>

                      <td>
                        <span
                          className={
                            `pill tableBadge ${
                              action.status ===
                              "completed"
                                ? "online"
                                : action.status ===
                                    "failed"
                                  ? "offline"
                                  : "degraded"
                            }`
                          }
                        >
                          {action.status}
                        </span>
                      </td>

                      <td className="muted">
                        {dateTime(
                          action.created_at
                        )}
                      </td>

                      <td>
                        <div className="botActions">
                          <Link
                            href={`/admin/telegram-actions/${action.id}`}
                            className="secondaryButton smallButton"
                          >
                            Detail
                          </Link>
                        </div>
                      </td>
                    </tr>
                  )
                )}
              </tbody>
            </table>
          </div>

          <div className="tableFooter">
            <span className="paginationInfo">
              Menampilkan maksimal 10 action
              terbaru dari {telegramActionsTotal}.
            </span>

            <Link
              href={`/admin/telegram-actions?user_id=${userId}`}
              className="secondaryButton smallButton"
            >
              Buka Telegram Actions
            </Link>
          </div>
        </section>
      )}


      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                USER AUDIT HISTORY
              </p>

              <h2>
                Riwayat Aksi Admin
              </h2>
            </div>
          </div>

          <div className="tableToolbarRight">
            <span className="panelMeta">
              {visibleAuditLogs.length} dari{" "}
              {userAuditLogs.length} aktivitas
              dimuat
            </span>
          </div>
        </div>

        <div className="dataTableWrap">
          <table className="dataTable">
            <thead>
              <tr>
                <th>
                  Aksi
                </th>

                <th>
                  Deskripsi
                </th>

                <th>
                  Waktu
                </th>
              </tr>
            </thead>

            <tbody>
              {userAuditLogs.length === 0 && (
                <tr>
                  <td colSpan={3}>
                    <div className="emptyState">
                      <strong>
                        Belum ada audit log
                        untuk user ini.
                      </strong>

                      <span>
                        Tidak ada aksi admin
                        yang tercatat.
                      </span>
                    </div>
                  </td>
                </tr>
              )}

              {visibleAuditLogs.map(
                (log) => (
                  <tr key={log.id}>
                    <td>
                      <strong className="breakable">
                        {log.action}
                      </strong>
                    </td>

                    <td>
                      <span
                        className="cellClamp"
                        title={log.description ?? undefined}
                      >
                        {log.description ?? "-"}
                      </span>
                    </td>

                    <td className="muted">
                      {dateTime(log.created_at)}
                    </td>
                  </tr>
                )
              )}
            </tbody>
          </table>
        </div>

        <div className="tableFooter">
          <span className="paginationInfo">
            Menampilkan maksimal 10 aktivitas
            terbaru.
          </span>

          <Link
            href={`/admin/audit-logs?user_id=${userId}`}
            className="secondaryButton smallButton"
          >
            Buka Semua Audit Log
          </Link>
        </div>
      </section>
    </AppShell>
  );
}
