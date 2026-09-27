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
  AuthUser,
  VipPackage,
  getMe,
  getPaymentPackage,
} from "@/lib/api";

function rupiah(value: number | null) {
  if (value === null) return "-";

  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(value);
}

function visibilityClass(
  isVisible: number | null
) {
  return isVisible === 1
    ? "visible"
    : "amber";
}

export default function PackageDetailPage() {
  const params = useParams();
  const router = useRouter();

  const rawId = Array.isArray(params.id)
    ? params.id[0]
    : params.id;

  const packageId = Number(rawId);

  const [user, setUser] =
    useState<AuthUser | null>(null);

  const [pkg, setPkg] =
    useState<VipPackage | null>(null);

  const [error, setError] = useState("");

  useEffect(() => {
    if (!Number.isInteger(packageId)) {
      router.replace("/admin/payment");
      return;
    }

    Promise.all([
      getMe(),
      getPaymentPackage(packageId),
    ])
      .then(([me, packageData]) => {
        setUser(me.data);
        setPkg(packageData.data);
      })
      .catch((e) => {
        setError(
          e instanceof Error
            ? e.message
            : "Gagal memuat paket."
        );

        getMe().catch(() => {
          router.replace("/login");
        });
      });
  }, [packageId, router]);

  if (!user || !pkg) {
    return (
      <AppShell
        user={user}
        title={pkg ? (pkg.nama ?? `Paket #${pkg.id}`) : "Package Detail"}
        subtitle={pkg ? `VIP Package ID ${pkg.id}` : `VIP Package ID ${packageId}`}
      >
        {error && (
          <div className="errorBox">
            {error}
          </div>
        )}
        <AdminContentLoading label="Package Detail" rows={4} />
      </AppShell>
    );
  }

  const displayName =
    pkg.nama ?? `Paket #${pkg.id}`;

  const durationLabel =
    pkg.duration_days != null
      ? `${pkg.duration_days} hari`
      : "Lifetime";

  return (
    <AppShell
      user={user}
      title={displayName}
      subtitle={`VIP Package ID ${pkg.id}`}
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
            PAYMENT / PACKAGE
          </p>

          <h1 className="breakable">
            {displayName}
          </h1>

          <p className="muted">
            {rupiah(pkg.harga)} ·{" "}
            {durationLabel} · Package{" "}
            <span className="mono">
              {pkg.id}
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
        <div className="inlineStat isSuccess">
          <span>
            Harga
          </span>

          <strong>
            {rupiah(pkg.harga)}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Durasi
          </span>

          <strong>
            {durationLabel}
          </strong>
        </div>

        <div
          className={
            pkg.is_visible === 1
              ? "inlineStat isSuccess"
              : "inlineStat isWarning"
          }
        >
          <span>
            Visibility
          </span>

          <strong>
            {pkg.is_visible === 1
              ? "visible"
              : "hidden"}
          </strong>
        </div>

        <div className="inlineStat">
          <span>
            Group ID
          </span>

          <strong className={
            pkg.group_id == null
              ? "isTimestamp"
              : undefined
          }>
            {pkg.group_id ?? "-"}
          </strong>
        </div>
      </section>


      <section className="opsSplit">
        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                PACKAGE
              </p>

              <h2>
                Informasi Paket
              </h2>
            </div>

            <span
              className={
                `pill tableBadge ${visibilityClass(
                  pkg.is_visible
                )}`
              }
            >
              {pkg.is_visible === 1
                ? "visible"
                : "hidden"}
            </span>
          </div>

          <div className="moduleList">
            <div className="moduleRow">
              <span>
                ID
              </span>

              <strong className="mono">
                {pkg.id}
              </strong>
            </div>

            <div className="moduleRow">
              <span>
                Nama
              </span>

              <strong className="breakable">
                {pkg.nama ?? "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>
                Harga
              </span>

              <strong className="mono">
                {rupiah(pkg.harga)}
              </strong>
            </div>

            <div className="moduleRow">
              <span>
                Durasi
              </span>

              <strong>
                {durationLabel}
              </strong>
            </div>

            <div className="moduleRow">
              <span>
                Group ID
              </span>

              {pkg.group_id !=
              null ? (
                <strong className="mono">
                  {pkg.group_id}
                </strong>
              ) : (
                <span className="muted">
                  -
                </span>
              )}
            </div>

            <div className="moduleRow">
              <span>
                Visibility
              </span>

              <span
                className={
                  `pill tableBadge ${visibilityClass(
                    pkg.is_visible
                  )}`
                }
              >
                {pkg.is_visible === 1
                  ? "visible"
                  : "hidden"}
              </span>
            </div>
          </div>
        </section>


        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">
                TELEGRAM CONTENT
              </p>

              <h2>
                Media &amp; Caption
              </h2>
            </div>
          </div>

          <div className="moduleList">
            <div className="moduleRow">
              <div>
                <strong>
                  Banner File ID
                </strong>

                <span className="mono breakable">
                  {pkg.banner_file_id ??
                    "Tidak ada banner"}
                </span>
              </div>
            </div>

            <div className="moduleRow">
              <div>
                <strong>
                  Caption
                </strong>

                <span
                  className="breakable"
                  style={{
                    whiteSpace: "pre-wrap",
                  }}
                >
                  {pkg.caption ??
                    "Tidak ada caption"}
                </span>
              </div>
            </div>
          </div>
        </section>
      </section>


      <div className="noteBox info">
        <strong>
          Halaman baca saja
        </strong>

        <p>
          Halaman ini hanya menampilkan state paket.
          Perubahan harga, durasi, visibility, dan
          lifecycle retire/reactivate dilakukan di
          Package Management, yang mewajibkan alasan
          perubahan dan audit.
        </p>
      </div>


      <div className="formActions">
        <Link
          href="/admin/payment"
          className="secondaryButton smallButton"
        >
          Kembali ke Payment
        </Link>
      </div>
    </AppShell>
  );
}
