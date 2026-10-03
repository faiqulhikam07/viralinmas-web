"use client";

import { FormEvent, useEffect, useState } from "react";
import { useRouter } from "next/navigation";

import { AppShell } from "@/components/app-shell";
import {
  AuthUser,
  BotData,
  getBots,
  getMe,
  updateBot,
} from "@/lib/api";

export default function BotsPage() {
  const router = useRouter();

  const [user, setUser] = useState<AuthUser | null>(null);
  const [bots, setBots] = useState<BotData[]>([]);
  const [selected, setSelected] = useState<BotData | null>(null);

  const [name, setName] = useState("");
  const [telegramBotId, setTelegramBotId] = useState("");
  const [botUsername, setBotUsername] = useState("");
  const [ownerPassword, setOwnerPassword] = useState("");

  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function loadBots() {
    const response = await getBots();
    setBots(response.data);

    if (selected) {
      const current = response.data.find(
        (bot) => bot.id === selected.id
      );

      if (current) {
        selectBot(current);
      }
    }
  }

  function selectBot(bot: BotData) {
    setSelected(bot);
    setName(bot.name);
    setTelegramBotId(bot.telegram_bot_id ?? "");
    setBotUsername(bot.username ?? "");
    setOwnerPassword("");
    setError("");
  }

  useEffect(() => {
    async function loadInitial() {
      let me;
      try {
        me = await getMe();
      } catch {
        router.replace("/login");
        return;
      }
      setUser(me.data);
      try {
        const botList = await getBots();
        setBots(botList.data);
      } catch (error) {
        setError(
          error instanceof Error ? error.message : "Data bot gagal dimuat."
        );
      }
    }
    loadInitial();
  }, [router]);

  async function saveBot(e: FormEvent) {
    e.preventDefault();

    if (!selected) return;

    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }

    setSaving(true);
    setError("");

    try {
      await updateBot(selected.id, {
        name,
        telegram_bot_id: telegramBotId || null,
        username: botUsername || null,
        owner_password: ownerPassword,
      });

      await loadBots();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal memperbarui bot."
      );
    } finally {
      setOwnerPassword("");
      setSaving(false);
    }
  }

  async function toggleBot(bot: BotData) {
    setError("");

    if (ownerPassword.length === 0) {
      setError("Password OWNER wajib diisi.");
      return;
    }

    setSaving(true);

    try {
      await updateBot(bot.id, {
        is_active: !bot.is_active,
        owner_password: ownerPassword,
      });

      await loadBots();
    } catch (e) {
      setError(
        e instanceof Error
          ? e.message
          : "Gagal mengubah status bot."
      );
    } finally {
      setOwnerPassword("");
      setSaving(false);
    }
  }

  if (!user) {
    return (
      <main className="loadingPage">
        Memuat bot...
      </main>
    );
  }

  return (
    <AppShell
      user={user}
      title="Bot Management"
      subtitle="Registry dan monitoring bot VIRALINMAS"
    >
      {error && (
        <div className="errorBox">
          {error}
        </div>
      )}

      <section className="grid">
        <section className="card">
          <p className="eyebrow">BOT REGISTRY</p>
          <h2>Daftar Bot</h2>

          <div className="moduleList">
            {bots.map((bot) => (
              <div className="moduleRow" key={bot.id}>
                <div>
                  <strong>{bot.name}</strong>

                  <span>
                    {bot.bot_key} · {bot.bot_type}
                  </span>

                  <span>
                    {bot.username
                      ? `@${bot.username.replace("@", "")}`
                      : "Username belum diisi"}
                  </span>

                  <span>
                    {bot.is_active
                      ? "Registry aktif"
                      : "Registry nonaktif"}
                  </span>

                  <span>
                    Last seen:{" "}
                    {bot.last_seen_at
                      ? new Date(
                          bot.last_seen_at
                        ).toLocaleString("id-ID")
                      : "Belum pernah heartbeat"}
                  </span>
                </div>

                <div className="botActions">
                  <span className={`pill ${bot.status}`}>
                    {bot.status}
                  </span>

                  {user.role === "OWNER" && (
                    <button
                      className="secondaryButton smallButton"
                      onClick={() => selectBot(bot)}
                    >
                      Edit
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="card">
          <p className="eyebrow">BOT CONTROL</p>

          {user.role !== "OWNER" ? (
            <>
              <h2>Read Only</h2>
              <p className="muted">
                ADMIN dapat melihat registry dan status bot.
                Perubahan konfigurasi hanya dapat dilakukan OWNER.
              </p>
            </>
          ) : !selected ? (
            <>
              <h2>Pilih Bot</h2>
              <p className="muted">
                Klik tombol Edit pada bot yang ingin dikelola.
              </p>
            </>
          ) : (
            <>
              <h2>{selected.name}</h2>

              <form
                className="adminForm"
                onSubmit={saveBot}
              >
                <label>Bot Key</label>
                <input
                  value={selected.bot_key}
                  disabled
                />

                <label>Bot Type</label>
                <input
                  value={selected.bot_type}
                  disabled
                />

                <label>Nama Bot</label>
                <input
                  value={name}
                  onChange={(e) =>
                    setName(e.target.value)
                  }
                  required
                />

                <label>Telegram Bot ID</label>
                <input
                  value={telegramBotId}
                  onChange={(e) =>
                    setTelegramBotId(e.target.value)
                  }
                  placeholder="Contoh: 1234567890"
                />

                <label>Telegram Username</label>
                <input
                  value={botUsername}
                  onChange={(e) =>
                    setBotUsername(e.target.value)
                  }
                  placeholder="Contoh: viralinmas_bot"
                />

                <label>Password OWNER saat ini</label>
                <input
                  type="password"
                  value={ownerPassword}
                  onChange={(e) =>
                    setOwnerPassword(e.target.value)
                  }
                  autoComplete="current-password"
                />

                <button
                  disabled={
                    saving ||
                    ownerPassword.length === 0
                  }
                >
                  {saving
                    ? "Menyimpan..."
                    : "Simpan Perubahan"}
                </button>
              </form>

              <button
                className="dangerButton"
                onClick={() => toggleBot(selected)}
                disabled={
                  saving ||
                  ownerPassword.length === 0
                }
              >
                {selected.is_active
                  ? "Nonaktifkan Registry"
                  : "Aktifkan Registry"}
              </button>
            </>
          )}
        </section>
      </section>
    </AppShell>
  );
}