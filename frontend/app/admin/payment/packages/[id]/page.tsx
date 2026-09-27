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

  return (
    <AppShell
      user={user}
      title={pkg.nama ?? `Paket #${pkg.id}`}
      subtitle={`VIP Package ID ${pkg.id}`}
    >
      <section className="grid">
        <section className="card">
          <p className="eyebrow">
            PACKAGE
          </p>

          <h2>Informasi Paket</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <span>ID</span>
              <strong>{pkg.id}</strong>
            </div>

            <div className="moduleRow">
              <span>Nama</span>
              <strong>
                {pkg.nama ?? "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Harga</span>
              <strong>
                {rupiah(pkg.harga)}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Group ID</span>
              <strong>
                {pkg.group_id ?? "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Visibility</span>

              <span
                className={`pill ${
                  pkg.is_visible === 1
                    ? "online"
                    : "offline"
                }`}
              >
                {pkg.is_visible === 1
                  ? "visible"
                  : "hidden"}
              </span>
            </div>
          </div>
        </section>

        <section className="card">
          <p className="eyebrow">
            TELEGRAM CONTENT
          </p>

          <h2>Media & Caption</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <div>
                <strong>
                  Banner File ID
                </strong>

                <span>
                  {pkg.banner_file_id ??
                    "Tidak ada banner"}
                </span>
              </div>
            </div>

            <div className="moduleRow">
              <div>
                <strong>Caption</strong>

                <span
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