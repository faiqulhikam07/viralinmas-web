"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  PaymentTalent, createPaymentTalent, deletePaymentTalent, getPaymentTalents, updatePaymentTalent,
} from "@/lib/payment-talents";

const PAGE_SUBTITLE =
  "Kelola talent Telegram/VCS · berbeda dari akun ADMIN website";


export default function PaymentTalentsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [talents, setTalents] = useState<PaymentTalent[]>([]);
  const [telegramId, setTelegramId] = useState("");
  const [nama, setNama] = useState("");
  const [vsEnabled, setVsEnabled] = useState(true);
  // Covered high-risk talent mutations require a fresh OWNER password.
  const [ownerPassword, setOwnerPassword] = useState("");
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

  function missingOwnerPassword(): boolean {
    if (ownerPassword.length > 0) {
      return false;
    }
    setError("Password OWNER wajib diisi.");
    return true;
  }

  async function load() {
    const response = await getPaymentTalents();
    setTalents(response.data);
  }

  useEffect(() => {
    getMe().then(async (response) => {
      if (response.data.role !== "OWNER") { router.replace("/admin/payment"); return; }
      setUser(response.data);
      await load();
    }).catch(() => router.replace("/login"));
  }, [router]);

  async function submit(e: FormEvent) {
    e.preventDefault(); setError("");
    const id = Number(telegramId);
    if (!Number.isSafeInteger(id) || id <= 0) { setError("Telegram user ID harus berupa angka positif."); return; }
    if (missingOwnerPassword()) return;
    setSaving(true);
    try {
      await createPaymentTalent({ id, nama: nama.trim(), vs_enabled: vsEnabled, owner_password: ownerPassword });
      setTelegramId(""); setNama(""); setVsEnabled(true); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Gagal menambah talent."); }
    finally { setOwnerPassword(""); setSaving(false); }
  }

  async function toggle(talent: PaymentTalent) {
    setError("");
    if (missingOwnerPassword()) return;
    try { await updatePaymentTalent(talent.id, { nama: talent.nama, vs_enabled: !talent.vs_enabled, owner_password: ownerPassword }); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Gagal mengubah talent."); }
    finally { setOwnerPassword(""); }
  }

  async function remove(talent: PaymentTalent) {
    if (!window.confirm(`Hapus talent ${talent.nama} (${talent.id})?`)) return;
    setError("");
    if (missingOwnerPassword()) return;
    try { await deletePaymentTalent(talent.id, ownerPassword); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Gagal menghapus talent."); }
    finally { setOwnerPassword(""); }
  }

  if (!user) return (
    <AppShell user={user} title="Talent Payment Bot" subtitle={PAGE_SUBTITLE}>
      <AdminContentLoading label="Talent Payment Bot" rows={4} />
    </AppShell>
  );

  const vsActiveCount =
    talents.filter((talent) => talent.vs_enabled).length;

  return (
    <AppShell user={user} title="Talent Payment Bot" subtitle={PAGE_SUBTITLE}>
      {error && (
        <div className="errorBox" role="alert">
          {error}
        </div>
      )}

      <section className="pageHeaderRow">
        <div>
          <p className="eyebrow">
            PAYMENT / TALENTS
          </p>

          <h1>
            Talent Payment Bot
          </h1>

          <p className="muted">
            Registry talent Telegram/VCS yang dikenal
            Payment Bot. Berbeda dari akun ADMIN
            website.
          </p>
        </div>
      </section>

      <section className="inlineStats">
        <div className="inlineStat">
          <span>Total Talent</span>
          <strong>{talents.length}</strong>
        </div>

        <div className="inlineStat isSuccess">
          <span>VCS Aktif</span>
          <strong>{vsActiveCount}</strong>
        </div>

        <div className="inlineStat isWarning">
          <span>VCS Nonaktif</span>
          <strong>{talents.length - vsActiveCount}</strong>
        </div>
      </section>

      <div className="noteBox info">
        <strong>
          OWNER only
        </strong>

        <p>
          Talent adalah entitas Payment Bot, bukan
          akun admin web. Menghapus talent tidak
          menghapus histori transaksi atau
          entitlement user.
        </p>
      </div>

      <section className="card cardDense">
        <div className="panelHeading">
          <div>
            <p className="eyebrow">OWNER RE-AUTH</p>
            <h2>Password OWNER saat ini</h2>
          </div>
        </div>

        <div className="adminForm adminFormDense">
          <label htmlFor="talent-owner-password">
            Password OWNER saat ini
          </label>
          <input
            autoComplete="current-password"
            id="talent-owner-password"
            onChange={(e) => setOwnerPassword(e.target.value)}
            type="password"
            value={ownerPassword}
          />

          <p className="fieldHint">
            Wajib untuk tambah, ubah, dan hapus
            talent. Field dikosongkan setelah
            setiap percobaan.
          </p>
        </div>
      </section>

      <section className="opsLayout">
        <section className="card cardTable">
          <div className="tableToolbar">
            <div className="panelHeading">
              <div>
                <p className="eyebrow">PAYMENT BOT TALENTS</p>
                <h2>Daftar Talent</h2>
              </div>
            </div>

            <span className="panelMeta">
              {talents.length} talent
            </span>
          </div>

          <div className="dataTableWrap">
            <table className="dataTable">
              <thead>
                <tr>
                  <th>Talent</th>
                  <th>Telegram ID</th>
                  <th>VCS</th>
                  <th>Aksi</th>
                </tr>
              </thead>

              <tbody>
                {talents.length === 0 && (
                  <tr>
                    <td colSpan={4}>
                      <div className="emptyState">
                        <strong>
                          Belum ada Talent Payment Bot.
                        </strong>

                        <span>
                          Tambahkan talent pertama
                          di panel Tambah Talent.
                        </span>
                      </div>
                    </td>
                  </tr>
                )}

                {talents.map((talent) => (
                  <tr
                    className={
                      talent.vs_enabled
                        ? undefined
                        : "isQuiet"
                    }
                    key={talent.id}
                  >
                    <td>
                      <strong>
                        {talent.nama}
                      </strong>
                    </td>

                    <td className="mono">
                      {talent.id}
                    </td>

                    <td>
                      <span
                        className={`pill tableBadge ${
                          talent.vs_enabled
                            ? "active"
                            : "offline"
                        }`}
                      >
                        {talent.vs_enabled
                          ? "aktif"
                          : "nonaktif"}
                      </span>
                    </td>

                    <td>
                      <div className="botActions">
                        <button
                          className="secondaryButton smallButton"
                          disabled={
                            ownerPassword.length === 0
                          }
                          onClick={() => toggle(talent)}
                          type="button"
                        >
                          {talent.vs_enabled
                            ? "Nonaktifkan"
                            : "Aktifkan"}
                        </button>

                        <button
                          className="dangerButton smallButton"
                          disabled={
                            ownerPassword.length === 0
                          }
                          onClick={() => remove(talent)}
                          type="button"
                        >
                          Hapus
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="card cardDense">
          <div className="panelHeading">
            <div>
              <p className="eyebrow">CREATE TALENT</p>
              <h2>Tambah Talent</h2>
            </div>
          </div>

          <form className="adminForm adminFormDense" onSubmit={submit}>
            <label>Telegram User ID</label>
            <input
              className="monoField"
              inputMode="numeric"
              value={telegramId}
              onChange={(e) => setTelegramId(e.target.value)}
              placeholder="123456789"
              required
            />

            <label>Nama Talent</label>
            <input
              value={nama}
              onChange={(e) => setNama(e.target.value)}
              required
            />

            <div className="switchRow">
              <label>
                <input
                  type="checkbox"
                  checked={vsEnabled}
                  onChange={(e) => setVsEnabled(e.target.checked)}
                />

                <span>VCS enabled</span>
              </label>

              <span
                className={`pill tableBadge ${
                  vsEnabled ? "active" : "offline"
                }`}
              >
                {vsEnabled ? "aktif" : "nonaktif"}
              </span>
            </div>

            <p className="fieldHint">
              Telegram user ID harus berupa angka
              positif dan tidak boleh sudah
              terdaftar.
            </p>

            <div className="formActions">
              <button
                disabled={
                  saving || ownerPassword.length === 0
                }
                type="submit"
              >
                {saving ? "Menyimpan..." : "Tambah Talent"}
              </button>
            </div>
          </form>
        </section>
      </section>
    </AppShell>
  );
}
