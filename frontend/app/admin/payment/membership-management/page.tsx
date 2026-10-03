"use client";

import {
  FormEvent,
  useEffect,
  useState,
} from "react";
import {
  useRouter,
} from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";

import {
  AuthUser,
  MembershipRevokePreview,
  PaymentMembership,
  PaymentMembershipSummary,
  getMe,
  getMembershipRevokePreview,
  getPaymentMembership,
  getPaymentMembershipSummary,
} from "@/lib/api";

import {
  MembershipRevokeResult,
  revokePaymentMembership,
} from "@/lib/payment-membership-write";

import {
  MembershipRestorePreview,
  MembershipRestoreResult,
  getMembershipRestorePreview,
  restorePaymentMembership,
} from "@/lib/payment-membership-restore";


function dateTime(
  value: string | null
) {
  if (!value) {
    return "-";
  }

  return new Date(
    value
  ).toLocaleString(
    "id-ID"
  );
}


function statusClass(
  status: string | null
) {
  if (
    status === "active" ||
    status === "Aktif"
  ) {
    return "online";
  }

  if (
    status === "pending" ||
    status === "processing"
  ) {
    return "degraded";
  }

  return "offline";
}


export default function MembershipManagementPage() {
  const router =
    useRouter();

  const [user, setUser] =
    useState<AuthUser | null>(
      null
    );

  const [summary, setSummary] =
    useState<PaymentMembershipSummary | null>(
      null
    );

  const [
    membership,
    setMembership,
  ] =
    useState<PaymentMembership | null>(
      null
    );

  const [
    revokePreview,
    setRevokePreview,
  ] =
    useState<MembershipRevokePreview | null>(
      null
    );

  const [
    revokeResult,
    setRevokeResult,
  ] =
    useState<MembershipRevokeResult | null>(
      null
    );

  const [
    restorePreview,
    setRestorePreview,
  ] =
    useState<MembershipRestorePreview | null>(
      null
    );

  const [
    restoreResult,
    setRestoreResult,
  ] =
    useState<MembershipRestoreResult | null>(
      null
    );

  const [
    userIdInput,
    setUserIdInput,
  ] =
    useState("");

  const [
    ownerPassword,
    setOwnerPassword,
  ] =
    useState("");

  const [
    revokeReason,
    setRevokeReason,
  ] =
    useState("");

  const [
    revokeConfirmation,
    setRevokeConfirmation,
  ] =
    useState("");

  const [
    restoreReason,
    setRestoreReason,
  ] =
    useState("");

  const [
    restoreConfirmation,
    setRestoreConfirmation,
  ] =
    useState("");

  const [
    loading,
    setLoading,
  ] =
    useState(true);

  const [
    searching,
    setSearching,
  ] =
    useState(false);

  const [
    revokePreviewLoadingPackageId,
    setRevokePreviewLoadingPackageId,
  ] =
    useState<number | null>(
      null
    );

  const [
    restorePreviewLoadingPackageId,
    setRestorePreviewLoadingPackageId,
  ] =
    useState<number | null>(
      null
    );

  const [
    revoking,
    setRevoking,
  ] =
    useState(false);

  const [
    restoring,
    setRestoring,
  ] =
    useState(false);

  const [
    error,
    setError,
  ] =
    useState("");

  const [
    success,
    setSuccess,
  ] =
    useState("");


  async function refreshSummary() {
    const response =
      await getPaymentMembershipSummary();

    setSummary(
      response.data
    );
  }


  async function refreshMembership(
    userId: number
  ) {
    const response =
      await getPaymentMembership(
        userId
      );

    setMembership(
      response.data
    );

    return response.data;
  }


  function clearRevoke() {
    setRevokePreview(
      null
    );

    setRevokeResult(
      null
    );

    setRevokeReason(
      ""
    );

    setRevokeConfirmation(
      ""
    );
  }


  function clearRestore() {
    setRestorePreview(
      null
    );

    setRestoreResult(
      null
    );

    setRestoreReason(
      ""
    );

    setRestoreConfirmation(
      ""
    );
  }


  useEffect(() => {
    async function bootstrap() {
      try {
        const [
          meResponse,
          summaryResponse,
        ] =
          await Promise.all([
            getMe(),
            getPaymentMembershipSummary(),
          ]);

        if (
          meResponse.data.role !==
          "OWNER"
        ) {
          router.replace(
            "/admin/payment"
          );

          return;
        }

        setUser(
          meResponse.data
        );

        setSummary(
          summaryResponse.data
        );

        const initialUserId =
          new URLSearchParams(
            window.location.search
          ).get("user_id");

        if (initialUserId) {
          const parsedUserId =
            Number(initialUserId);

          if (
            Number.isInteger(parsedUserId) &&
            parsedUserId > 0
          ) {
            setUserIdInput(
              String(parsedUserId)
            );

            try {
              await refreshMembership(
                parsedUserId
              );
            } catch (e) {
              setMembership(null);

              setError(
                e instanceof Error
                  ? e.message
                  : "Membership tidak ditemukan."
              );
            }
          }
        }
      } catch {
        router.replace(
          "/login"
        );

        return;
      } finally {
        setLoading(
          false
        );
      }
    }

    bootstrap();
  }, [router]);


  async function searchMembership(
    e: FormEvent
  ) {
    e.preventDefault();

    setError("");
    setSuccess("");

    clearRevoke();
    clearRestore();

    const userId =
      Number(
        userIdInput
      );

    if (
      !Number.isInteger(
        userId
      ) ||
      userId <= 0
    ) {
      setError(
        "User ID harus berupa angka Telegram User ID yang valid."
      );

      return;
    }

    setSearching(
      true
    );

    try {
      await refreshMembership(
        userId
      );
    } catch (e) {
      setMembership(
        null
      );

      setError(
        e instanceof Error
          ? e.message
          : "Membership tidak ditemukan."
      );
    } finally {
      setSearching(
        false
      );
    }
  }


  async function previewRevoke(
    packageId: number
  ) {
    if (!membership) {
      return;
    }

    setError("");
    setSuccess("");

    clearRevoke();
    clearRestore();

    setRevokePreviewLoadingPackageId(
      packageId
    );

    try {
      const response =
        await getMembershipRevokePreview(
          membership.user.user_id,
          packageId
        );

      setRevokePreview(
        response.data
      );

      setTimeout(() => {
        document
          .getElementById(
            "revoke-preview"
          )
          ?.scrollIntoView({
            behavior:
              "smooth",
            block:
              "start",
          });
      }, 50);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal membuat revoke preview."
      );
    } finally {
      setRevokePreviewLoadingPackageId(
        null
      );
    }
  }


  async function previewRestore(
    packageId: number
  ) {
    if (!membership) {
      return;
    }

    setError("");
    setSuccess("");

    clearRevoke();
    clearRestore();

    setRestorePreviewLoadingPackageId(
      packageId
    );

    try {
      const response =
        await getMembershipRestorePreview(
          membership.user.user_id,
          packageId
        );

      setRestorePreview(
        response.data
      );

      setTimeout(() => {
        document
          .getElementById(
            "restore-preview"
          )
          ?.scrollIntoView({
            behavior:
              "smooth",
            block:
              "start",
          });
      }, 50);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal membuat restore preview."
      );
    } finally {
      setRestorePreviewLoadingPackageId(
        null
      );
    }
  }


  async function executeRevoke(
    e: FormEvent
  ) {
    e.preventDefault();

    if (
      !membership ||
      !revokePreview
    ) {
      return;
    }

    setError("");
    setSuccess("");

    setRevokeResult(
      null
    );

    if (
      !revokePreview.can_revoke
    ) {
      setError(
        "Tidak ada akses aktif yang dapat direvoke."
      );

      return;
    }

    if (
      revokeConfirmation !==
      "REVOKE"
    ) {
      setError(
        'Ketik "REVOKE" dengan huruf kapital untuk konfirmasi.'
      );

      return;
    }

    if (
      ownerPassword.length === 0
    ) {
      setError(
        "Password OWNER wajib diisi."
      );

      return;
    }

    const cleanReason =
      revokeReason.trim();

    if (
      cleanReason.length <
      3
    ) {
      setError(
        "Alasan revoke minimal 3 karakter."
      );

      return;
    }

    setRevoking(
      true
    );

    try {
      const response =
        await revokePaymentMembership(
          revokePreview.user_id,
          revokePreview.package_id,
          {
            confirmation:
              "REVOKE",
            reason:
              cleanReason,
            ownerPassword,
          }
        );

      setRevokeResult(
        response.data
      );

      await Promise.all([
        refreshMembership(
          revokePreview.user_id
        ),
        refreshSummary(),
      ]);

      const newPreview =
        await getMembershipRevokePreview(
          revokePreview.user_id,
          revokePreview.package_id
        );

      setRevokePreview(
        newPreview.data
      );

      setRevokeReason(
        ""
      );
      setOwnerPassword(
        ""
      );

      setRevokeConfirmation(
        ""
      );

      setSuccess(
        "Membership berhasil direvoke di PostgreSQL DEV."
      );

      setTimeout(() => {
        document
          .getElementById(
            "revoke-result"
          )
          ?.scrollIntoView({
            behavior:
              "smooth",
            block:
              "start",
          });
      }, 50);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal melakukan revoke membership."
      );
    } finally {
      setRevoking(
        false
      );
    }
  }


  async function executeRestore(
    e: FormEvent
  ) {
    e.preventDefault();

    if (
      !membership ||
      !restorePreview
    ) {
      return;
    }

    setError("");
    setSuccess("");

    setRestoreResult(
      null
    );

    if (
      !restorePreview.can_restore
    ) {
      setError(
        "Membership ini tidak dapat direstore."
      );

      return;
    }

    if (
      restoreConfirmation !==
      "RESTORE"
    ) {
      setError(
        'Ketik "RESTORE" dengan huruf kapital untuk konfirmasi.'
      );

      return;
    }

    if (
      ownerPassword.length === 0
    ) {
      setError(
        "Password OWNER wajib diisi."
      );

      return;
    }

    const cleanReason =
      restoreReason.trim();

    if (
      cleanReason.length <
      3
    ) {
      setError(
        "Alasan restore minimal 3 karakter."
      );

      return;
    }

    setRestoring(
      true
    );

    try {
      const response =
        await restorePaymentMembership(
          restorePreview.user_id,
          restorePreview.package_id,
          {
            confirmation:
              "RESTORE",
            reason:
              cleanReason,
            ownerPassword,
          }
        );

      setRestoreResult(
        response.data
      );

      await Promise.all([
        refreshMembership(
          restorePreview.user_id
        ),
        refreshSummary(),
      ]);

      const newPreview =
        await getMembershipRestorePreview(
          restorePreview.user_id,
          restorePreview.package_id
        );

      setRestorePreview(
        newPreview.data
      );

      setRestoreReason(
        ""
      );
      setOwnerPassword(
        ""
      );

      setRestoreConfirmation(
        ""
      );

      setSuccess(
        "Membership berhasil direstore di PostgreSQL DEV."
      );

      setTimeout(() => {
        document
          .getElementById(
            "restore-result"
          )
          ?.scrollIntoView({
            behavior:
              "smooth",
            block:
              "start",
          });
      }, 50);
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal melakukan restore membership."
      );
    } finally {
      setRestoring(
        false
      );
    }
  }


  if (
    loading ||
    !user ||
    !summary
  ) {
    return (
      <AppShell
        user={user}
        title="Membership Management"
        subtitle="Audit, revoke & restore akses VIP · PostgreSQL DEV"
      >
        {error && (
          <div className="errorBox">
            {error}
          </div>
        )}
        <AdminContentLoading label="Membership Management" rows={4} />
      </AppShell>
    );
  }


  return (
    <AppShell
      user={user}
      title="Membership Management"
      subtitle="Audit, revoke & restore akses VIP · PostgreSQL DEV"
    >
      {error && (
        <div
          className="errorBox"
          role="alert"
        >
          {error}
        </div>
      )}

      {success && (
        <div
          className="successBox"
          role="status"
        >
          {success}
        </div>
      )}


      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">
            PAYMENT / MEMBERSHIP
          </p>

          <h1>
            Membership Management
          </h1>

          <p className="muted">
            Cari user, periksa akses aktif, lalu
            revoke/restore lewat preview
            dengan alasan tercatat.
          </p>
        </div>
      </section>


      <section className="inlineStats">
        <div className="inlineStat isSuccess">
          <span>
            Active Entitlements
          </span>

          <strong>
            {summary.active_entitlements}
          </strong>
        </div>

        <div className="inlineStat isSuccess">
          <span>
            Active Member Links
          </span>

          <strong>
            {summary.active_member_links}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Entitlement Users
          </span>

          <strong>
            {summary.entitlement_users}
          </strong>
        </div>

        <div
          className={`inlineStat ${
            summary.orphan_entitlement_users > 0
              ? "isWarning"
              : undefined
          }`}
        >
          <span>
            Legacy / Orphan Users
          </span>

          <strong>
            {summary.orphan_entitlement_users}
          </strong>
        </div>
      </section>


      <section className="card cardTable">
        <div className="tableToolbar">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                USER LOOKUP
              </p>

              <h2>
                Cari Membership User
              </h2>
            </div>
          </div>

          <form
            className="toolbarForm"
            onSubmit={searchMembership}
          >
            <label className="toolbarField">
              <span>
                Telegram User ID
              </span>

              <input
                type="number"
                value={userIdInput}
                onChange={(e) =>
                  setUserIdInput(
                    e.target.value
                  )
                }
                placeholder="Contoh: 990000001"
              />
            </label>

            <button
              disabled={searching}
              type="submit"
            >
              {searching
                ? "Mencari..."
                : "Cari Membership"}
            </button>

            {membership && (
              <span className="panelMeta">
                User {membership.user.user_id}
              </span>
            )}
          </form>
        </div>
      </section>


      <div className="noteBox">
        <p>
          {summary.note}
        </p>
      </div>


      {membership && (
        <>
          <section className="opsSplit">
            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    USER PROFILE
                  </p>

                  <h2>
                    User {membership.user.user_id}
                  </h2>
                </div>

                <span className="panelMeta">
                  {membership.user.first_name ??
                    "Tanpa nama"}
                </span>
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>
                    Database User Row
                  </span>

                  <span
                    className={`pill tableBadge ${
                      membership.user.user_exists
                        ? "active"
                        : "amber"
                    }`}
                  >
                    {membership.user.user_exists
                      ? "available"
                      : "legacy / missing"}
                  </span>
                </div>

                <div className="moduleRow">
                  <span>
                    Username
                  </span>

                  <strong>
                    {membership.user.username
                      ? `@${membership.user.username.replace(
                          "@",
                          ""
                        )}`
                      : "-"}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Join Date
                  </span>

                  <strong>
                    {dateTime(
                      membership.user.join_date
                    )}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Last Active
                  </span>

                  <strong>
                    {dateTime(
                      membership.user.last_active
                    )}
                  </strong>
                </div>
              </div>
            </section>


            <section className="card cardDense">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    ACCESS SUMMARY
                  </p>

                  <h2>
                    Membership
                  </h2>
                </div>
              </div>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>
                    Active Entitlements
                  </span>

                  <strong>
                    {
                      membership.entitlements_active
                    }
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Total Entitlements
                  </span>

                  <strong>
                    {
                      membership.entitlements_total
                    }
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Active Member Links
                  </span>

                  <strong>
                    {
                      membership.member_links_active
                    }
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Total Member Links
                  </span>

                  <strong>
                    {
                      membership.member_links_total
                    }
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Package IDs
                  </span>

                  <strong>
                    {membership.package_ids.length >
                    0
                      ? membership.package_ids.join(
                          ", "
                        )
                      : "-"}
                  </strong>
                </div>
              </div>
            </section>
          </section>


          <section className="card cardTable">
            <div className="tableToolbar">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    ENTITLEMENTS
                  </p>

                  <h2>
                    Hak Akses Paket
                  </h2>
                </div>
              </div>

              <span className="panelMeta">
                {membership.entitlements_active}/
                {membership.entitlements_total} aktif
              </span>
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
                      Dibuat / Diperbarui
                    </th>

                    <th>
                      Berakhir
                    </th>

                    <th>
                      Catatan
                    </th>

                    <th>
                      Status
                    </th>

                    <th>
                      Aksi
                    </th>
                  </tr>
                </thead>

                <tbody>
                  {membership.entitlements.length ===
                    0 && (
                    <tr>
                      <td colSpan={7}>
                        <div className="emptyState">
                          <strong>
                            Tidak ada entitlement.
                          </strong>

                          <span>
                            User ini belum
                            mempunyai hak akses
                            paket.
                          </span>
                        </div>
                      </td>
                    </tr>
                  )}

                  {membership.entitlements.map(
                    (item) => (
                      <tr
                        className={
                          item.is_active
                            ? undefined
                            : "isQuiet"
                        }
                        key={item.id}
                      >
                        <td>
                          <strong>
                            {item.package_name ??
                              `Package #${item.package_id}`}
                          </strong>

                          <small>
                            Package ID{" "}
                            {item.package_id}
                          </small>
                        </td>

                        <td>
                          <span>
                            {item.source}
                          </span>

                          <small>
                            Ref:{" "}
                            {item.source_ref ??
                              "-"}
                          </small>
                        </td>

                        <td className="muted">
                          <span>
                            {dateTime(
                              item.created_at
                            )}
                          </span>

                          <small>
                            {dateTime(
                              item.updated_at
                            )}
                          </small>
                        </td>

                        <td>
                          {item.expires_at
                            ? dateTime(
                                item.expires_at
                              )
                            : "Lifetime"}
                        </td>

                        <td>
                          {item.note ? (
                            <span
                              className="cellClamp"
                              title={item.note}
                            >
                              {item.note}
                            </span>
                          ) : (
                            <span className="muted">
                              -
                            </span>
                          )}
                        </td>

                        <td>
                          <span
                            className={`pill tableBadge ${statusClass(
                              item.is_expired
                                ? "expired"
                                : item.status
                            )}`}
                          >
                            {item.is_expired
                              ? "expired"
                              : item.status}
                          </span>
                        </td>

                        <td>
                          <div className="botActions">
                            {(item.is_active ||
                              membership.member_links.some(
                                (link) =>
                                  link.package_id ===
                                    item.package_id &&
                                  link.status ===
                                    "Aktif"
                              )) && (
                              <button
                                className="secondaryButton smallButton"
                                disabled={
                                  revokePreviewLoadingPackageId ===
                                  item.package_id
                                }
                                onClick={() =>
                                  void previewRevoke(
                                    item.package_id
                                  )
                                }
                                type="button"
                              >
                                {revokePreviewLoadingPackageId ===
                                item.package_id
                                  ? "Loading..."
                                  : "Preview Revoke"}
                              </button>
                            )}

                            {item.status ===
                              "revoked" &&
                              !item.is_expired && (
                                <button
                                  className="secondaryButton smallButton"
                                  disabled={
                                    restorePreviewLoadingPackageId ===
                                    item.package_id
                                  }
                                  onClick={() =>
                                    void previewRestore(
                                      item.package_id
                                    )
                                  }
                                  type="button"
                                >
                                  {restorePreviewLoadingPackageId ===
                                  item.package_id
                                    ? "Loading..."
                                    : "Preview Restore"}
                                </button>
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


          <section className="card cardTable">
            <div className="tableToolbar">
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    PROVISIONING
                  </p>

                  <h2>
                    Member Links / Group Access
                  </h2>
                </div>
              </div>

              <span className="panelMeta">
                {membership.member_links_active}/
                {membership.member_links_total} aktif
              </span>
            </div>

            <div className="dataTableWrap">
              <table className="dataTable">
                <thead>
                  <tr>
                    <th>
                      Grup
                    </th>

                    <th>
                      Paket
                    </th>

                    <th>
                      Chat ID
                    </th>

                    <th>
                      Transaction
                    </th>

                    <th>
                      Join
                    </th>

                    <th>
                      Status
                    </th>

                    <th>
                      Aksi
                    </th>
                  </tr>
                </thead>

                <tbody>
                  {membership.member_links.length ===
                    0 && (
                    <tr>
                      <td colSpan={7}>
                        <div className="emptyState">
                          <strong>
                            Tidak ada member
                            link.
                          </strong>

                          <span>
                            User ini belum
                            punya akses grup
                            untuk paket mana
                            pun.
                          </span>
                        </div>
                      </td>
                    </tr>
                  )}

                  {membership.member_links.map(
                    (item) => (
                      <tr
                        className={
                          item.status === "Aktif"
                            ? undefined
                            : "isQuiet"
                        }
                        key={item.id}
                      >
                        <td>
                          <strong>
                            {item.group_name ??
                              item.package_name ??
                              `Member Link #${item.id}`}
                          </strong>

                          <small>
                            Link #
                            {item.id}
                          </small>
                        </td>

                        <td>
                          <span>
                            {item.package_name ??
                              "Paket tidak diketahui"}
                          </span>

                          <small>
                            Package ID{" "}
                            {item.package_id ??
                              "-"}
                          </small>
                        </td>

                        <td className="mono muted">
                          {item.chat_id ??
                            "-"}
                        </td>

                        <td className="mono">
                          {item.transaction_code ??
                            "-"}
                        </td>

                        <td className="muted">
                          {dateTime(
                            item.join_date
                          )}
                        </td>

                        <td>
                          <span
                            className={`pill tableBadge ${statusClass(
                              item.status
                            )}`}
                          >
                            {item.status ??
                              "unknown"}
                          </span>
                        </td>

                        <td>
                          <div className="botActions">
                            {item.status ===
                              "Dihapus" &&
                              item.package_id !==
                                null &&
                              !membership.entitlements.some(
                                (entitlement) =>
                                  entitlement.package_id ===
                                    item.package_id &&
                                  entitlement.is_expired
                              ) && (
                                <button
                                  className="secondaryButton smallButton"
                                  disabled={
                                    restorePreviewLoadingPackageId ===
                                    item.package_id
                                  }
                                  onClick={() =>
                                    void previewRestore(
                                      item.package_id as number
                                    )
                                  }
                                  type="button"
                                >
                                  {restorePreviewLoadingPackageId ===
                                  item.package_id
                                    ? "Loading..."
                                    : "Preview Restore"}
                                </button>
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


          {!membership.user.user_exists && (
            <div className="noteBox warning">
              <strong>
                Legacy membership
              </strong>

              <p>
                User ini tidak mempunyai row
                pada tabel users, tetapi masih
                mempunyai data akses pada
                entitlement atau member link.
                Histori tersebut tidak dihapus
                otomatis.
              </p>
            </div>
          )}


          {revokePreview && (
            <section
              id="revoke-preview"
              className="card cardDense"
            >
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    REVOKE PREVIEW
                  </p>

                  <h2>
                    Dampak Revoke
                  </h2>
                </div>

                <span className="panelMeta">
                  Preview — belum
                  ada perubahan
                </span>
              </div>

              <div className="inlineStats">
                <div className="inlineStat">
                  <span>
                    User ID
                  </span>

                  <strong>
                    {revokePreview.user_id}
                  </strong>
                </div>

                <div className="inlineStat">
                  <span>
                    Package ID
                  </span>

                  <strong>
                    {revokePreview.package_id}
                  </strong>
                </div>

                <div
                  className={`inlineStat ${
                    revokePreview.active_entitlements_count >
                    0
                      ? "isDanger"
                      : undefined
                  }`}
                >
                  <span>
                    Entitlements
                    Terdampak
                  </span>

                  <strong>
                    {
                      revokePreview.active_entitlements_count
                    }
                  </strong>
                </div>

                <div
                  className={`inlineStat ${
                    revokePreview.active_member_links_count >
                    0
                      ? "isDanger"
                      : undefined
                  }`}
                >
                  <span>
                    Member Links
                    Terdampak
                  </span>

                  <strong>
                    {
                      revokePreview.active_member_links_count
                    }
                  </strong>
                </div>
              </div>


              <div className="moduleList">
                <div className="moduleRow">
                  <span>
                    Package
                  </span>

                  <strong>
                    {revokePreview.package_name ??
                      `Package #${revokePreview.package_id}`}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Package Group ID
                  </span>

                  <strong>
                    {revokePreview.package_group_id ??
                      "-"}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Entitlement IDs
                  </span>

                  <strong>
                    {revokePreview.active_entitlement_ids.length >
                    0
                      ? revokePreview.active_entitlement_ids.join(
                          ", "
                        )
                      : "-"}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Member Link IDs
                  </span>

                  <strong>
                    {revokePreview.active_member_link_ids.length >
                    0
                      ? revokePreview.active_member_link_ids.join(
                          ", "
                        )
                      : "-"}
                  </strong>
                </div>
              </div>


              <div
                className={`noteBox ${
                  revokePreview.can_revoke
                    ? "warning"
                    : "success"
                }`}
              >
                <strong>
                  {revokePreview.can_revoke
                    ? "Revoke tersedia"
                    : "Tidak ada akses aktif yang perlu direvoke"}
                </strong>

                <p>
                  {revokePreview.warning}
                </p>
              </div>


              {revokePreview.can_revoke && (
                <form
                  className="adminForm adminFormDense dangerZone"
                  onSubmit={executeRevoke}
                >
                  <strong>
                    Konfirmasi Revoke
                  </strong>

                  <label>
                    Alasan Revoke
                  </label>

                  <textarea
                    value={revokeReason}
                    onChange={(e) =>
                      setRevokeReason(
                        e.target.value
                      )
                    }
                    placeholder="Contoh: Testing revoke membership DEV"
                    rows={3}
                  />

                  <label>
                    Password OWNER saat ini
                  </label>

                  <input
                    type="password"
                    value={ownerPassword}
                    onChange={(e) =>
                      setOwnerPassword(
                        e.target.value
                      )
                    }
                    autoComplete="current-password"
                  />

                  <label>
                    Ketik REVOKE untuk konfirmasi
                  </label>

                  <input
                    className="confirmInput"
                    value={revokeConfirmation}
                    onChange={(e) =>
                      setRevokeConfirmation(
                        e.target.value
                      )
                    }
                    placeholder="REVOKE"
                    autoComplete="off"
                  />

                  <button
                    className="dangerButton"
                    type="submit"
                    disabled={
                      revoking ||
                      revokeConfirmation !==
                        "REVOKE" ||
                      ownerPassword.length ===
                        0 ||
                      revokeReason.trim().length <
                        3
                    }
                  >
                    {revoking
                      ? "Memproses Revoke..."
                      : "Revoke Membership"}
                  </button>

                  <p className="fieldHint">
                    Tidak ada kick/remove Telegram.
                  </p>
                </form>
              )}

              <button
                className="secondaryButton"
                onClick={clearRevoke}
                type="button"
              >
                Tutup Preview
              </button>
            </section>
          )}


          {restorePreview && (
            <section
              id="restore-preview"
              className="card cardDense"
            >
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    RESTORE PREVIEW
                  </p>

                  <h2>
                    Dampak Restore
                  </h2>
                </div>

                <span className="panelMeta">
                  Preview — belum
                  ada perubahan
                </span>
              </div>

              <div className="inlineStats">
                <div className="inlineStat">
                  <span>
                    User ID
                  </span>

                  <strong>
                    {restorePreview.user_id}
                  </strong>
                </div>

                <div className="inlineStat">
                  <span>
                    Package ID
                  </span>

                  <strong>
                    {restorePreview.package_id}
                  </strong>
                </div>

                <div
                  className={`inlineStat ${
                    restorePreview.revoked_entitlements_count >
                    0
                      ? "isSuccess"
                      : undefined
                  }`}
                >
                  <span>
                    Entitlements
                    Restore
                  </span>

                  <strong>
                    {
                      restorePreview.revoked_entitlements_count
                    }
                  </strong>
                </div>

                <div
                  className={`inlineStat ${
                    restorePreview.inactive_member_links_count >
                    0
                      ? "isSuccess"
                      : undefined
                  }`}
                >
                  <span>
                    Member Links
                    Restore
                  </span>

                  <strong>
                    {
                      restorePreview.inactive_member_links_count
                    }
                  </strong>
                </div>

                <div
                  className={`inlineStat ${
                    restorePreview.expired_entitlements_count >
                    0
                      ? "isWarning"
                      : undefined
                  }`}
                >
                  <span>
                    Entitlements
                    Kedaluwarsa
                  </span>

                  <strong>
                    {
                      restorePreview.expired_entitlements_count
                    }
                  </strong>
                </div>
              </div>


              <div className="moduleList">
                <div className="moduleRow">
                  <span>
                    Package
                  </span>

                  <strong>
                    {restorePreview.package_name ??
                      `Package #${restorePreview.package_id}`}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Package Group ID
                  </span>

                  <strong>
                    {restorePreview.package_group_id ??
                      "-"}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Revoked Entitlement IDs
                  </span>

                  <strong>
                    {restorePreview.revoked_entitlement_ids.length >
                    0
                      ? restorePreview.revoked_entitlement_ids.join(
                          ", "
                        )
                      : "-"}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Expired Entitlement IDs
                  </span>

                  <strong>
                    {restorePreview.expired_entitlement_ids.length >
                    0
                      ? restorePreview.expired_entitlement_ids.join(
                          ", "
                        )
                      : "-"}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Inactive Member Link IDs
                  </span>

                  <strong>
                    {restorePreview.inactive_member_link_ids.length >
                    0
                      ? restorePreview.inactive_member_link_ids.join(
                          ", "
                        )
                      : "-"}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Existing Active Entitlement
                  </span>

                  <strong>
                    {restorePreview.has_active_entitlement
                      ? "YES"
                      : "NO"}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Existing Active Member Link
                  </span>

                  <strong>
                    {restorePreview.has_active_member_link
                      ? "YES"
                      : "NO"}
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Provisioning Conflict IDs
                  </span>

                  <strong>
                    {restorePreview.conflict_member_link_ids.length >
                    0
                      ? restorePreview.conflict_member_link_ids.join(
                          ", "
                        )
                      : "-"}
                  </strong>
                </div>
              </div>


              <div
                className={`noteBox ${
                  restorePreview.can_restore
                    ? "success"
                    : "danger"
                }`}
              >
                <strong>
                  {restorePreview.can_restore
                    ? "Restore tersedia"
                    : "Restore diblokir"}
                </strong>

                <p>
                  {restorePreview.warning}
                </p>
              </div>


              {restorePreview.can_restore && (
                <form
                  className="adminForm adminFormDense"
                  onSubmit={executeRestore}
                >
                  <strong>
                    Konfirmasi Restore
                  </strong>

                  <label>
                    Alasan Restore
                  </label>

                  <textarea
                    value={restoreReason}
                    onChange={(e) =>
                      setRestoreReason(
                        e.target.value
                      )
                    }
                    placeholder="Contoh: Testing restore membership DEV"
                    rows={3}
                  />

                  <label>
                    Password OWNER saat ini
                  </label>

                  <input
                    type="password"
                    value={ownerPassword}
                    onChange={(e) =>
                      setOwnerPassword(
                        e.target.value
                      )
                    }
                    autoComplete="current-password"
                  />

                  <label>
                    Ketik RESTORE untuk konfirmasi
                  </label>

                  <input
                    className="confirmInput"
                    value={restoreConfirmation}
                    onChange={(e) =>
                      setRestoreConfirmation(
                        e.target.value
                      )
                    }
                    placeholder="RESTORE"
                    autoComplete="off"
                  />

                  <button
                    type="submit"
                    disabled={
                      restoring ||
                      restoreConfirmation !==
                        "RESTORE" ||
                      ownerPassword.length ===
                        0 ||
                      restoreReason.trim().length <
                        3
                    }
                  >
                    {restoring
                      ? "Memproses Restore..."
                      : "Restore Membership"}
                  </button>

                  <p className="fieldHint">
                    Belum ada invite/add user ke Telegram.
                  </p>
                </form>
              )}

              <button
                className="secondaryButton"
                onClick={clearRestore}
                type="button"
              >
                Tutup Preview
              </button>
            </section>
          )}


          {revokeResult && (
            <section
              id="revoke-result"
              className="card cardDense"
            >
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    REVOKE RESULT
                  </p>

                  <h2>
                    Revoke Berhasil
                  </h2>
                </div>
              </div>

              <div className="inlineStats">
                <div className="inlineStat">
                  <span>
                    Entitlements
                    Revoked
                  </span>

                  <strong>
                    {revokeResult.entitlements_revoked}
                  </strong>
                </div>

                <div className="inlineStat">
                  <span>
                    Member Links
                    Deactivated
                  </span>

                  <strong>
                    {
                      revokeResult.member_links_deactivated
                    }
                  </strong>
                </div>

                <div className="inlineStat">
                  <span>
                    Telegram Action
                  </span>

                  <strong>
                    {revokeResult.telegram_action_performed
                      ? "YES"
                      : "NO"}
                  </strong>
                </div>
              </div>

              <div className="noteBox success">
                {revokeResult.message}
              </div>
            </section>
          )}


          {restoreResult && (
            <section
              id="restore-result"
              className="card cardDense"
            >
              <div className="panelHeading">
                <div>
                  <p className="eyebrow">
                    RESTORE RESULT
                  </p>

                  <h2>
                    Restore Berhasil
                  </h2>
                </div>
              </div>

              <div className="inlineStats">
                <div className="inlineStat">
                  <span>
                    Entitlements
                    Restored
                  </span>

                  <strong>
                    {
                      restoreResult.entitlements_restored
                    }
                  </strong>
                </div>

                <div className="inlineStat">
                  <span>
                    Member Links
                    Restored
                  </span>

                  <strong>
                    {
                      restoreResult.member_links_restored
                    }
                  </strong>
                </div>

                <div className="inlineStat">
                  <span>
                    Telegram Action
                  </span>

                  <strong>
                    {restoreResult.telegram_action_performed
                      ? "YES"
                      : "NO"}
                  </strong>
                </div>
              </div>

              <div className="noteBox success">
                {restoreResult.message}
              </div>
            </section>
          )}
        </>
      )}
    </AppShell>
  );
}