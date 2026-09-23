import Link from "next/link";
import { PublicShell } from "@/components/public-shell";
import homeStyles from "../page.module.css";
import styles from "./page.module.css";

const REVISION_DATE = "23 September 2026";

export default function PrivacyPage() {
  return (
    <PublicShell>
      <section className={homeStyles.hero}>
        <div className={homeStyles.heroContent}>
          <div className={homeStyles.eyebrow}>
            <span aria-hidden="true">🔒</span>
            <span>Kebijakan Privasi</span>
          </div>
          <h1>Kebijakan Privasi VIRALINMAS Digital</h1>
          <p className={homeStyles.heroSubtitle}>
            VIRALINMAS Digital berkomitmen untuk melindungi data
            pribadi pelanggan sesuai dengan kebutuhan layanan.
            Halaman ini menjelaskan data apa yang diproses, untuk
            tujuan apa, dan bagaimana data tersebut dikelola.
          </p>
        </div>
      </section>

      <section className={homeStyles.section}>
        <div className={styles.container}>
          <article className={styles.sectionCard}>
            <h2>1. Data Apa yang Diproses</h2>
            <p>
              VIRALINMAS Digital hanya memproses data pribadi yang
              diperlukan untuk menyediakan layanan. Data yang mungkin
              diproses meliputi:
            </p>
            <ul className={styles.list}>
              <li>Nama atau identitas pelanggan</li>
              <li>Telegram user ID atau username, jika digunakan dalam layanan</li>
              <li>Informasi kontak (email atau nomor yang diberikan pelanggan)</li>
              <li>Data pesanan dan riwayat transaksi</li>
              <li>Status pembayaran</li>
              <li>Paket atau layanan yang dibeli</li>
            </ul>
          </article>

          <article className={styles.sectionCard}>
            <h2>2. Tujuan Pengolahan Data</h2>
            <p>
              Data pribadi diproses untuk tujuan berikut:
            </p>
            <ul className={styles.list}>
              <li>Memproses pesanan dan memenuhi kewajiban kontrak</li>
              <li>Memberikan dan memelihara akses ke layanan yang dibeli</li>
              <li>Menyediakan dukungan teknis kepada pelanggan</li>
              <li>Keamanan dan pencegahan penyalahgunaan layanan</li>
              <li>Pencatatan transaksi dan administrasi</li>
            </ul>
          </article>

          <article className={styles.sectionCard}>
            <h2>3. Pembayaran dan Data Sensitif</h2>
            <p>
              VIRALINMAS Digital tidak mengumpulkan atau menyimpan data
              pembayaran sensitif seperti PIN, OTP, atau credential
              kartu pembayaran. Informasi pembayaran diproses oleh
              provider pembayaran yang terpercaya. VIRALINMAS Digital
              hanya menerima konfirmasi status pembayaran dari provider
              tersebut.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>4. Pembagian Data Pihak Ketiga</h2>
            <p>
              VIRALINMAS Digital tidak menjual atau membagikan data
              pribadi pelanggan kepada pihak ketiga untuk tujuan
              pemasaran atau periklanan. Data hanya dibagikan kepada
              provider pembayaran yang diperlukan untuk memproses
              transaksi, serta kepada pihak ketiga yang secara tegas
              dibutuhkan untuk menjalankan layanan sesuai kontrak.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>5. Hak Pelanggan</h2>
            <p>
              Pelanggan berhak untuk:
            </p>
            <ul className={styles.list}>
              <li>Meminta koreksi data pribadi yang tidak akurat</li>
              <li>Meminta penghapusan data sepanjang tidak bertentangan
                dengan kebutuhan transaksi atau kewajiban penyimpanan
                yang sah</li>
              <li>Menanyakan data apa yang diproses oleh VIRALINMAS
                Digital</li>
            </ul>
            <p>
              Untuk mengajukan permintaan terkait data pribadi, hubungi
              halaman <Link href="/contact">Kontak</Link>.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>6. Penyimpanan Data</h2>
            <p>
              Data pribadi disimpan selama diperlukan untuk memenuhi
              tujuan pengolahan yang dijelaskan di atas. Setelah
              tujuan terpenuhi dan tidak ada kewajiban hukum untuk
              penyimpanan lebih lanjut, data akan dihapus atau
              dianonimkan.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>7. Perubahan Kebijakan</h2>
            <p>
              VIRALINMAS Digital dapat memperbarui kebijakan ini dari
              waktu ke waktu. Perubahan akan dicerminkan di halaman
              ini. Pelanggan disarankan untuk membaca kebijakan ini
              secara berkala.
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
