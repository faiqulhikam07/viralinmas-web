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
  PaymentTransactionDetail,
  getMe,
  getPaymentTransaction,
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

export default function TransactionDetailPage() {
  const params = useParams();
  const router = useRouter();

  const [user, setUser] =
    useState<AuthUser | null>(null);

  const [transaction, setTransaction] =
    useState<PaymentTransactionDetail | null>(
      null
    );

  const [error, setError] = useState("");

  const transactionId = Number(params.id);

  useEffect(() => {
    if (
      !Number.isInteger(transactionId)
    ) {
      router.replace("/payment");
      return;
    }

    Promise.all([
      getMe(),
      getPaymentTransaction(
        transactionId
      ),
    ])
      .then(([me, data]) => {
        setUser(me.data);
        setTransaction(data.data);
      })
      .catch((e) => {
        if (e instanceof Error) {
          setError(e.message);
        }
      });
  }, [router, transactionId]);

  if (!user || !transaction) {
    return (
      <main className="loadingPage">
        {error
          ? error
          : "Memuat transaksi..."}
      </main>
    );
  }

  return (
    <AppShell
      user={user}
      title="Transaction Detail"
      subtitle={
        transaction.transaction_code ??
        `Transaction #${transaction.id}`
      }
    >
      <section className="grid">
        <section className="card">
          <p className="eyebrow">
            TRANSACTION
          </p>

          <h2>Informasi Transaksi</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <span>ID</span>
              <strong>
                {transaction.id}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Transaction Code</span>
              <strong>
                {transaction.transaction_code ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Status</span>
              <strong>
                {transaction.status ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Nominal</span>
              <strong>
                {rupiah(
                  transaction.harga_bayar
                )}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Source</span>
              <strong>
                {transaction.source ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Created</span>
              <strong>
                {dateTime(
                  transaction.created_at
                )}
              </strong>
            </div>
          </div>
        </section>

        <section className="card">
          <p className="eyebrow">
            CUSTOMER
          </p>

          <h2>User & Paket</h2>

          <div className="moduleList">
            <div className="moduleRow">
              <span>User ID</span>

              {transaction.user_id ? (
                <Link
                  href={`/payment/users/${transaction.user_id}`}
                  className="secondaryButton smallButton"
                >
                  {transaction.user_id}
                </Link>
              ) : (
                <strong>-</strong>
              )}
            </div>

            <div className="moduleRow">
              <span>Package Type</span>
              <strong>
                {transaction.package_type ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Package Label</span>
              <strong>
                {transaction.package_label ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Promo</span>
              <strong>
                {transaction.promo_used ??
                  "-"}
              </strong>
            </div>

            <div className="moduleRow">
              <span>Created By</span>
              <strong>
                {transaction.created_by ??
                  "-"}
              </strong>
            </div>
          </div>
        </section>
      </section>

      <section className="card dashboardSection">
        <p className="eyebrow">
          TRANSACTION ITEMS
        </p>

        <h2>Snapshot Paket</h2>

        <div className="moduleList">
          {transaction.items.length ===
            0 && (
            <div className="moduleRow">
              <span className="muted">
                Tidak ada transaction_items.
              </span>
            </div>
          )}

          {transaction.items.map(
            (item) => (
              <div
                className="moduleRow"
                key={item.id}
              >
                <div>
                  <strong>
                    {
                      item.package_name_snapshot
                    }
                  </strong>

                  <span>
                    Package ID{" "}
                    {item.package_id}
                  </span>

                  <span>
                    Snapshot{" "}
                    {rupiah(
                      item.package_price_snapshot
                    )}
                  </span>
                </div>
              </div>
            )
          )}
        </div>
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