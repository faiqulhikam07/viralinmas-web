import { PublicShell } from "@/components/public-shell";
import homeStyles from "../page.module.css";
import styles from "./page.module.css";

const REVISION_DATE = "23 September 2026";

export default function ContactPage() {
  return (
    <PublicShell>
      <section className={homeStyles.hero}>
        <div className={homeStyles.heroContent}>
          <div className={homeStyles.eyebrow}>
            <span aria-hidden="true">📬</span>
            <span>Kontak</span>
          </div>
          <h1>Hubungi VIRALINMAS Digital</h1>
          <p className={homeStyles.heroSubtitle}>
            Pertanyaan seputar produk, rental, source code, atau
            dukungan teknis dapat disampaikan melalui cara
            kontak yang tersedia di bawah ini.
          </p>
        </div>
      </section>

      <section className={homeStyles.section}>
        <div className={styles.container}>
          <article className={styles.brandCard}>
            <h2>VIRALINMAS Digital</h2>
            <p className={styles.brandDesc}>
              Pengembangan, penyewaan, dan penjualan solusi bot
              Telegram serta otomasi digital untuk bisnis dan
              komunitas.
            </p>
            <p className={styles.website}>
              Website:{" "}
              <a href="https://viralinmas.biz.id">
                https://viralinmas.biz.id
              </a>
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>Kontak Resmi</h2>
            <p>
              Kanal kontak resmi akan tersedia pada website ini
              setelah dikonfirmasi oleh pihak VIRALINMAS Digital.
              Untuk pertanyaan mendesak, silakan kunjungi
              website resmi di <a href="https://viralinmas.biz.id">
              viralinmas.biz.id</a>.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>Jam Respons</h2>
            <p>
              VIRALINMAS Digital berusaha merespons setiap
              pertanyaan dalam waktu sesingkat mungkin. Untuk
              pertanyaan teknis selama masa rental aktif,
              dukungan teknis tersedia sesuai prioritas dan
              tingkat kendala.
            </p>
          </article>

          <p className={styles.lastUpdated}>
            Terakhir diperbarui: {REVISION_DATE}
          </p>
        </div>
      </section>
    </PublicShell>
  );
}
