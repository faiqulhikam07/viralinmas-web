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

import { AppShell } from "@/components/app-shell";
import {
  AuthUser,
  MemberLink,
  PaymentTransaction,
  PaymentUser,
  VipEntitlement,
  getMe,
  getPaymentEntitlements,
  getPaymentMemberLinks,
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

  const [error, setError] = useState("");

  useEffect(() => {
    if (!Number.isInteger(userId)) {
      router.replace("/payment");
      return;
    }

    Promise.all([
      getMe(),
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
    ])
      .then(
        ([
          me,
          userData,
          transactionData,
          entitlementData,
          linkData,
        ]) => {
          setAdmin(me.data);
          setPaymentUser(
            userData.data
          );
          setTransactions(
            transactionData.data
          );
          setEntitlements(
            entitlementData.data
          );
          setLinks(linkData.data);
        }
      )
      .catch((e) => {
        setError(
          e instanceof Error
            ? e.message
            : "Gagal memuat user."
        );
      });
  }, [router, userId]);

  if (!admin || !paymentUser) {
    return (
      <main className="loadingPage">
        {error
          ? error
          : "Memuat user..."}
      </main>
    );
  }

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
                  href={`/payment/transactions/${transaction.id}`}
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
            {entitlements.map(
              (item) => (
                <div
                  className="moduleRow"
                  key={item.id}
                >
                  <div>
                    <strong>
                      Package #
                      {item.package_id}
                    </strong>

                    <span>
                      {item.source}
                    </span>
                  </div>

                  <span
                    className={`pill ${
                      item.status ===
                      "active"
                        ? "online"
                        : "offline"
                    }`}
                  >
                    {item.status}
                  </span>
                </div>
              )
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
                    Package{" "}
                    {link.package_id ??
                      "-"}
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
          href="/payment"
          className="secondaryButton"
        >
          Kembali ke Payment
        </Link>
      </div>
    </AppShell>
  );
}