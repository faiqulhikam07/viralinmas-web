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
        <div className="errorBox">
          {error}
        </div>
      )}

      {success && (
        <div
          style={{
            marginBottom:
              "18px",
            padding:
              "13px 15px",
            border:
              "1px solid #bbf7d0",
            borderRadius:
              "10px",
            background:
              "#f0fdf4",
            color:
              "#166534",
            fontSize:
              "13px",
          }}
        >
          {success}
        </div>
      )}


      <section className="statsGrid">
        <div className="statCard">
          <span>
            Active Entitlements
          </span>

          <strong>
            {
              summary.active_entitlements
            }
          </strong>
        </div>

        <div className="statCard">
          <span>
            Active Member Links
          </span>

          <strong>
            {
              summary.active_member_links
            }
          </strong>
        </div>

        <div className="statCard">
          <span>
            Entitlement Users
          </span>

          <strong>
            {
              summary.entitlement_users
            }
          </strong>
        </div>

        <div className="statCard">
          <span>
            Legacy / Orphan Users
          </span>

          <strong>
            {
              summary.orphan_entitlement_users
            }
          </strong>
        </div>
      </section>


      <section className="card dashboardSection">
        <p className="eyebrow">
          USER LOOKUP
        </p>

        <h2>
          Cari Membership User
        </h2>

        <form
          className="adminForm"
          onSubmit={
            searchMembership
          }
        >
          <label>
            Telegram User ID
          </label>

          <input
            type="number"
            value={
              userIdInput
            }
            onChange={(e) =>
              setUserIdInput(
                e.target.value
              )
            }
            placeholder="Contoh: 990000001"
          />

          <button
            disabled={
              searching
            }
          >
            {searching
              ? "Mencari..."
              : "Cari Membership"}
          </button>
        </form>

        <div
          style={{
            marginTop:
              "16px",
            padding:
              "13px 15px",
            border:
              "1px solid #e2e8f0",
            borderRadius:
              "10px",
            background:
              "#f8fafc",
          }}
        >
          <p
            className="muted"
            style={{
              margin: 0,
              lineHeight:
                "1.6",
            }}
          >
            {
              summary.note
            }
          </p>
        </div>
      </section>


      {membership && (
        <>
          <section
            className="grid"
            style={{
              marginTop:
                "20px",
            }}
          >
            <section className="card">
              <p className="eyebrow">
                USER PROFILE
              </p>

              <h2>
                User
              </h2>

              <div className="moduleList">
                <div className="moduleRow">
                  <span>
                    User ID
                  </span>

                  <strong>
                    {
                      membership.user.user_id
                    }
                  </strong>
                </div>

                <div className="moduleRow">
                  <span>
                    Database User Row
                  </span>

                  <span
                    className={`pill ${
                      membership.user.user_exists
                        ? "online"
                        : "degraded"
                    }`}
                  >
                    {membership.user.user_exists
                      ? "available"
                      : "legacy / missing"}
                  </span>
                </div>

                <div className="moduleRow">
                  <span>
                    Nama
                  </span>

                  <strong>
                    {membership.user.first_name ??
                      "-"}
                  </strong>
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


            <section className="card">
              <p className="eyebrow">
                ACCESS SUMMARY
              </p>

              <h2>
                Membership
              </h2>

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


          <section className="card dashboardSection">
            <p className="eyebrow">
              ENTITLEMENTS
            </p>

            <h2>
              Hak Akses Paket
            </h2>

            <div className="moduleList">
              {membership.entitlements.length ===
                0 && (
                <div className="moduleRow">
                  <span className="muted">
                    User tidak memiliki entitlement.
                  </span>
                </div>
              )}

              {membership.entitlements.map(
                (item) => (
                  <div
                    className="moduleRow"
                    key={
                      item.id
                    }
                  >
                    <div>
                      <strong>
                        {item.package_name ??
                          `Package #${item.package_id}`}
                      </strong>

                      <span>
                        Package ID{" "}
                        {
                          item.package_id
                        }{" "}
                        · Source{" "}
                        {
                          item.source
                        }
                      </span>

                      <span>
                        Source Ref:{" "}
                        {item.source_ref ??
                          "-"}
                      </span>

                      <span>
                        Created:{" "}
                        {dateTime(
                          item.created_at
                        )}
                      </span>

                      <span>
                        Updated:{" "}
                        {dateTime(
                          item.updated_at
                        )}
                      </span>

                      <span>
                        Berakhir:{" "}
                        {item.expires_at
                          ? dateTime(
                              item.expires_at
                            )
                          : "Lifetime"}
                      </span>

                      {item.note && (
                        <span>
                          Note:{" "}
                          {
                            item.note
                          }
                        </span>
                      )}
                    </div>

                    <div className="botActions">
                      <span
                        className={`pill ${statusClass(
                          item.is_expired
                            ? "expired"
                            : item.status
                        )}`}
                      >
                        {item.is_expired
                          ? "expired"
                          : item.status}
                      </span>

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
                            previewRevoke(
                              item.package_id
                            )
                          }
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
                            previewRestore(
                              item.package_id
                            )
                          }
                        >
                          {restorePreviewLoadingPackageId ===
                          item.package_id
                            ? "Loading..."
                            : "Preview Restore"}
                        </button>
                      )}
                    </div>
                  </div>
                )
              )}
            </div>
          </section>


          <section className="card dashboardSection">
            <p className="eyebrow">
              PROVISIONING
            </p>

            <h2>
              Member Links / Group Access
            </h2>

            <div className="moduleList">
              {membership.member_links.length ===
                0 && (
                <div className="moduleRow">
                  <span className="muted">
                    Tidak ada member link untuk user ini.
                  </span>
                </div>
              )}

              {membership.member_links.map(
                (item) => (
                  <div
                    className="moduleRow"
                    key={
                      item.id
                    }
                  >
                    <div>
                      <strong>
                        {item.group_name ??
                          item.package_name ??
                          `Member Link #${item.id}`}
                      </strong>

                      <span>
                        {item.package_name ??
                          "Paket tidak diketahui"}{" "}
                        · Package ID{" "}
                        {item.package_id ??
                          "-"}
                      </span>

                      <span>
                        Chat ID:{" "}
                        {item.chat_id ??
                          "-"}
                      </span>

                      <span>
                        Transaction:{" "}
                        {item.transaction_code ??
                          "-"}
                      </span>

                      <span>
                        Join:{" "}
                        {dateTime(
                          item.join_date
                        )}
                      </span>
                    </div>

                    <div className="botActions">
                      <span
                        className={`pill ${statusClass(
                          item.status
                        )}`}
                      >
                        {item.status ??
                          "unknown"}
                      </span>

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
                              previewRestore(
                                item.package_id as number
                              )
                            }
                          >
                            {restorePreviewLoadingPackageId ===
                            item.package_id
                              ? "Loading..."
                              : "Preview Restore"}
                          </button>
                        )}
                    </div>
                  </div>
                )
              )}
            </div>
          </section>


          {!membership.user.user_exists && (
            <section
              style={{
                marginTop:
                  "20px",
                padding:
                  "15px 17px",
                border:
                  "1px solid #fde68a",
                borderRadius:
                  "10px",
                background:
                  "#fffbeb",
              }}
            >
              <strong>
                Legacy membership
              </strong>

              <p
                style={{
                  margin:
                    "8px 0 0",
                  fontSize:
                    "13px",
                  lineHeight:
                    "1.6",
                }}
              >
                User ini tidak mempunyai row
                pada tabel users, tetapi masih
                mempunyai data akses pada
                entitlement atau member link.
                Histori tersebut tidak dihapus
                otomatis.
              </p>
            </section>
          )}


          {revokePreview && (
            <section
              id="revoke-preview"
              className="card dashboardSection"
              style={{
                marginTop:
                  "20px",
              }}
            >
              <p className="eyebrow">
                REVOKE PREVIEW
              </p>

              <h2>
                Dampak Revoke
              </h2>

              <div className="statsGrid">
                <div className="statCard">
                  <span>
                    User ID
                  </span>

                  <strong>
                    {
                      revokePreview.user_id
                    }
                  </strong>
                </div>

                <div className="statCard">
                  <span>
                    Package ID
                  </span>

                  <strong>
                    {
                      revokePreview.package_id
                    }
                  </strong>
                </div>

                <div className="statCard">
                  <span>
                    Entitlements Terdampak
                  </span>

                  <strong>
                    {
                      revokePreview.active_entitlements_count
                    }
                  </strong>
                </div>

                <div className="statCard">
                  <span>
                    Member Links Terdampak
                  </span>

                  <strong>
                    {
                      revokePreview.active_member_links_count
                    }
                  </strong>
                </div>
              </div>


              <div
                className="moduleList"
                style={{
                  marginTop:
                    "18px",
                }}
              >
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
                style={{
                  marginTop:
                    "16px",
                  padding:
                    "15px 17px",
                  border:
                    revokePreview.can_revoke
                      ? "1px solid #fde68a"
                      : "1px solid #bbf7d0",
                  borderRadius:
                    "10px",
                  background:
                    revokePreview.can_revoke
                      ? "#fffbeb"
                      : "#f0fdf4",
                }}
              >
                <strong>
                  {revokePreview.can_revoke
                    ? "Revoke tersedia"
                    : "Tidak ada akses aktif yang perlu direvoke"}
                </strong>

                <p
                  style={{
                    margin:
                      "8px 0 0",
                    fontSize:
                      "13px",
                    lineHeight:
                      "1.6",
                  }}
                >
                  {
                    revokePreview.warning
                  }
                </p>
              </div>


              {revokePreview.can_revoke && (
                <form
                  className="adminForm"
                  onSubmit={
                    executeRevoke
                  }
                  style={{
                    marginTop:
                      "18px",
                    padding:
                      "16px",
                    border:
                      "1px solid #fecaca",
                    borderRadius:
                      "10px",
                    background:
                      "#fef2f2",
                  }}
                >
                  <strong>
                    Konfirmasi Revoke
                  </strong>

                  <label>
                    Alasan Revoke
                  </label>

                  <textarea
                    value={
                      revokeReason
                    }
                    onChange={(e) =>
                      setRevokeReason(
                        e.target.value
                      )
                    }
                    placeholder="Contoh: Testing revoke membership DEV"
                    rows={4}
                    style={{
                      width:
                        "100%",
                      padding:
                        "12px 13px",
                      border:
                        "1px solid #e2e8f0",
                      borderRadius:
                        "10px",
                      resize:
                        "vertical",
                      font:
                        "inherit",
                    }}
                  />

                  <label>
                    Ketik REVOKE untuk konfirmasi
                  </label>

                  <input
                    value={
                      revokeConfirmation
                    }
                    onChange={(e) =>
                      setRevokeConfirmation(
                        e.target.value
                      )
                    }
                    placeholder="REVOKE"
                    autoComplete="off"
                  />

                  <button
                    type="submit"
                    disabled={
                      revoking ||
                      revokeConfirmation !==
                        "REVOKE" ||
                      revokeReason.trim().length <
                        3
                    }
                    style={{
                      background:
                        "#b91c1c",
                    }}
                  >
                    {revoking
                      ? "Memproses Revoke..."
                      : "Revoke Membership"}
                  </button>

                  <p
                    style={{
                      margin: 0,
                      fontSize:
                        "12px",
                    }}
                  >
                    Tidak ada kick/remove Telegram.
                  </p>
                </form>
              )}

              <button
                className="secondaryButton"
                style={{
                  marginTop:
                    "14px",
                }}
                onClick={
                  clearRevoke
                }
              >
                Tutup Preview
              </button>
            </section>
          )}


          {restorePreview && (
            <section
              id="restore-preview"
              className="card dashboardSection"
              style={{
                marginTop:
                  "20px",
              }}
            >
              <p className="eyebrow">
                RESTORE PREVIEW
              </p>

              <h2>
                Dampak Restore
              </h2>

              <div className="statsGrid">
                <div className="statCard">
                  <span>
                    User ID
                  </span>

                  <strong>
                    {
                      restorePreview.user_id
                    }
                  </strong>
                </div>

                <div className="statCard">
                  <span>
                    Package ID
                  </span>

                  <strong>
                    {
                      restorePreview.package_id
                    }
                  </strong>
                </div>

                <div className="statCard">
                  <span>
                    Entitlements Restore
                  </span>

                  <strong>
                    {
                      restorePreview.revoked_entitlements_count
                    }
                  </strong>
                </div>

                <div className="statCard">
                  <span>
                    Member Links Restore
                  </span>

                  <strong>
                    {
                      restorePreview.inactive_member_links_count
                    }
                  </strong>
                </div>

                <div className="statCard">
                  <span>
                    Entitlements Kedaluwarsa
                  </span>

                  <strong>
                    {
                      restorePreview.expired_entitlements_count
                    }
                  </strong>
                </div>
              </div>


              <div
                className="moduleList"
                style={{
                  marginTop:
                    "18px",
                }}
              >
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
                style={{
                  marginTop:
                    "16px",
                  padding:
                    "15px 17px",
                  border:
                    restorePreview.can_restore
                      ? "1px solid #bbf7d0"
                      : "1px solid #fecaca",
                  borderRadius:
                    "10px",
                  background:
                    restorePreview.can_restore
                      ? "#f0fdf4"
                      : "#fef2f2",
                }}
              >
                <strong>
                  {restorePreview.can_restore
                    ? "Restore tersedia"
                    : "Restore diblokir"}
                </strong>

                <p
                  style={{
                    margin:
                      "8px 0 0",
                    fontSize:
                      "13px",
                    lineHeight:
                      "1.6",
                  }}
                >
                  {
                    restorePreview.warning
                  }
                </p>
              </div>


              {restorePreview.can_restore && (
                <form
                  className="adminForm"
                  onSubmit={
                    executeRestore
                  }
                  style={{
                    marginTop:
                      "18px",
                    padding:
                      "16px",
                    border:
                      "1px solid #bbf7d0",
                    borderRadius:
                      "10px",
                    background:
                      "#f0fdf4",
                  }}
                >
                  <strong>
                    Konfirmasi Restore
                  </strong>

                  <label>
                    Alasan Restore
                  </label>

                  <textarea
                    value={
                      restoreReason
                    }
                    onChange={(e) =>
                      setRestoreReason(
                        e.target.value
                      )
                    }
                    placeholder="Contoh: Testing restore membership DEV"
                    rows={4}
                    style={{
                      width:
                        "100%",
                      padding:
                        "12px 13px",
                      border:
                        "1px solid #e2e8f0",
                      borderRadius:
                        "10px",
                      resize:
                        "vertical",
                      font:
                        "inherit",
                    }}
                  />

                  <label>
                    Ketik RESTORE untuk konfirmasi
                  </label>

                  <input
                    value={
                      restoreConfirmation
                    }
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
                      restoreReason.trim().length <
                        3
                    }
                  >
                    {restoring
                      ? "Memproses Restore..."
                      : "Restore Membership"}
                  </button>

                  <p
                    style={{
                      margin: 0,
                      fontSize:
                        "12px",
                    }}
                  >
                    Belum ada invite/add user ke Telegram.
                  </p>
                </form>
              )}

              <button
                className="secondaryButton"
                style={{
                  marginTop:
                    "14px",
                }}
                onClick={
                  clearRestore
                }
              >
                Tutup Preview
              </button>
            </section>
          )}


          {revokeResult && (
            <section
              id="revoke-result"
              className="card dashboardSection"
              style={{
                marginTop:
                  "20px",
              }}
            >
              <p className="eyebrow">
                REVOKE RESULT
              </p>

              <h2>
                Revoke Berhasil
              </h2>

              <div className="statsGrid">
                <div className="statCard">
                  <span>
                    Entitlements Revoked
                  </span>

                  <strong>
                    {
                      revokeResult.entitlements_revoked
                    }
                  </strong>
                </div>

                <div className="statCard">
                  <span>
                    Member Links Deactivated
                  </span>

                  <strong>
                    {
                      revokeResult.member_links_deactivated
                    }
                  </strong>
                </div>

                <div className="statCard">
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

              <div
                style={{
                  marginTop:
                    "14px",
                  padding:
                    "14px 16px",
                  border:
                    "1px solid #bbf7d0",
                  borderRadius:
                    "10px",
                  background:
                    "#f0fdf4",
                }}
              >
                {
                  revokeResult.message
                }
              </div>
            </section>
          )}


          {restoreResult && (
            <section
              id="restore-result"
              className="card dashboardSection"
              style={{
                marginTop:
                  "20px",
              }}
            >
              <p className="eyebrow">
                RESTORE RESULT
              </p>

              <h2>
                Restore Berhasil
              </h2>

              <div className="statsGrid">
                <div className="statCard">
                  <span>
                    Entitlements Restored
                  </span>

                  <strong>
                    {
                      restoreResult.entitlements_restored
                    }
                  </strong>
                </div>

                <div className="statCard">
                  <span>
                    Member Links Restored
                  </span>

                  <strong>
                    {
                      restoreResult.member_links_restored
                    }
                  </strong>
                </div>

                <div className="statCard">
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

              <div
                style={{
                  marginTop:
                    "14px",
                  padding:
                    "14px 16px",
                  border:
                    "1px solid #bbf7d0",
                  borderRadius:
                    "10px",
                  background:
                    "#f0fdf4",
                }}
              >
                {
                  restoreResult.message
                }
              </div>
            </section>
          )}
        </>
      )}
    </AppShell>
  );
}