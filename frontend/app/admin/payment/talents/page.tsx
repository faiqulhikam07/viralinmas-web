"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";
import { AuthUser, getMe } from "@/lib/api";
import {
  PaymentTalent, createPaymentTalent, deletePaymentTalent, getPaymentTalents, updatePaymentTalent,
} from "@/lib/payment-talents";

export default function PaymentTalentsPage() {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [talents, setTalents] = useState<PaymentTalent[]>([]);
  const [telegramId, setTelegramId] = useState("");
  const [nama, setNama] = useState("");
  const [vsEnabled, setVsEnabled] = useState(true);
  const [error, setError] = useState("");
  const [saving, setSaving] = useState(false);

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
    setSaving(true);
    try {
      await createPaymentTalent({ id, nama: nama.trim(), vs_enabled: vsEnabled });
      setTelegramId(""); setNama(""); setVsEnabled(true); await load();
    } catch (e) { setError(e instanceof Error ? e.message : "Gagal menambah talent."); }
    finally { setSaving(false); }
  }

  async function toggle(talent: PaymentTalent) {
    setError("");
    try { await updatePaymentTalent(talent.id, { nama: talent.nama, vs_enabled: !talent.vs_enabled }); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Gagal mengubah talent."); }
  }

  async function remove(talent: PaymentTalent) {
    if (!window.confirm(`Hapus talent ${talent.nama} (${talent.id})?`)) return;
    setError("");
    try { await deletePaymentTalent(talent.id); await load(); }
    catch (e) { setError(e instanceof Error ? e.message : "Gagal menghapus talent."); }
  }

  if (!user) return (
    <AppShell user={user} title="Talent Payment Bot" subtitle="Kelola talent Telegram/VCS · berbeda dari akun ADMIN website">
      <AdminContentLoading label="Talent Payment Bot" rows={4} />
    </AppShell>
  );

  return (
    <AppShell user={user} title="Talent Payment Bot" subtitle="Kelola talent Telegram/VCS · berbeda dari akun ADMIN website">
      {error && <div className="errorBox">{error}</div>}
      <section className="grid">
        <section className="card">
          <p className="eyebrow">CREATE TALENT</p><h2>Tambah Talent</h2>
          <form className="adminForm" onSubmit={submit}>
            <label>Telegram User ID</label>
            <input inputMode="numeric" value={telegramId} onChange={(e) => setTelegramId(e.target.value)} required />
            <label>Nama Talent</label>
            <input value={nama} onChange={(e) => setNama(e.target.value)} required />
            <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
              <input type="checkbox" checked={vsEnabled} onChange={(e) => setVsEnabled(e.target.checked)} style={{ width: "auto" }} />
              VCS enabled
            </label>
            <button disabled={saving}>{saving ? "Menyimpan..." : "Tambah Talent"}</button>
          </form>
        </section>
        <section className="card">
          <p className="eyebrow">PAYMENT BOT TALENTS</p><h2>Daftar Talent</h2>
          <div className="moduleList">
            {talents.map((talent) => (
              <div className="moduleRow" key={talent.id}>
                <div><strong>{talent.nama}</strong><span>{talent.id} · {talent.vs_enabled ? "VCS aktif" : "VCS nonaktif"}</span></div>
                <div style={{ display: "flex", gap: 8 }}>
                  <button className="secondaryButton smallButton" onClick={() => toggle(talent)}>{talent.vs_enabled ? "Nonaktifkan" : "Aktifkan"}</button>
                  <button className="secondaryButton smallButton" onClick={() => remove(talent)}>Hapus</button>
                </div>
              </div>
            ))}
            {talents.length === 0 && <p className="muted">Belum ada Talent Payment Bot.</p>}
          </div>
        </section>
      </section>
    </AppShell>
  );
}
