import Link from "next/link";
import { PublicShell } from "@/components/public-shell";
import homeStyles from "../page.module.css";
import styles from "./page.module.css";

const REVISION_DATE = "23 September 2026";

export default function TermsPage() {
  return (
    <PublicShell>
      <section className={homeStyles.hero}>
        <div className={homeStyles.heroContent}>
          <div className={homeStyles.eyebrow}>
            <span aria-hidden="true">📜</span>
            <span>Syarat dan Ketentuan</span>
          </div>
          <h1>Syarat dan Ketentuan Penggunaan VIRALINMAS Digital</h1>
          <p className={homeStyles.heroSubtitle}>
            Syarat dan ketentuan ini mengatur penggunaan layanan
            VIRALINMAS Digital, termasuk rental bot, pembelian
            source code, dan dukungan teknis. Dengan menggunakan
            layanan VIRALINMAS, Anda menyetujui ketentuan yang
            tercantum di bawah ini.
          </p>
        </div>
      </section>

      <section className={homeStyles.section}>
        <div className={styles.container}>
          <article className={styles.sectionCard}>
            <h2>1. Penerimaan Syarat</h2>
            <p>
              Dengan mengakses atau menggunakan layanan VIRALINMAS
              Digital — termasuk melihat katalog produk, memesan,
              atau membeli source code — Anda menyetujui syarat dan
              ketentuan ini. Jika Anda tidak menyetujui bagian mana
              pun, Anda tidak boleh menggunakan layanan ini.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>2. Deskripsi Layanan</h2>
            <p>
              VIRALINMAS Digital menyediakan solusi bot Telegram
              dan otomasi digital untuk bisnis dan komunitas.
              Layanan tersedia dalam dua opsi:
            </p>
            <ul className={styles.list}>
              <li><strong>Rental</strong> — Sewa bot selama
                masa tertentu dengan server dan pemeliharaan yang
                dikelola oleh VIRALINMAS.</li>
              <li><strong>Beli Source Code</strong> — Pembelian
                sekali bayar untuk mendapatkan full source code
                aplikasi.</li>
            </ul>
          </article>

          <article className={styles.sectionCard}>
            <h2>3. Ketentuan Rental</h2>
            <p>
              <strong>Masa Rental:</strong> Masa rental berlaku
              selama 30 hari sejak layanan diaktifkan. Selama
              masa aktif, hosting dan dukungan teknis termasuk
              dalam sewa.
            </p>
            <p>
              <strong>Setup Awal:</strong> Setup awal disediakan
              tanpa biaya tambahan.
            </p>
            <p>
              <strong>Hosting:</strong> Hosting termasuk selama
              masa rental aktif. Setelah rental berakhir, layanan
              dapat dinonaktifkan sampai diperpanjang.
            </p>
            <p>
              <strong>Support Teknis:</strong> Dukungan teknis
              tersedia selama masa rental aktif. Laporan kendala
              dapat dikirim kapan saja. Waktu penanganan mengikuti
              prioritas dan tingkat kendala. Bug yang berasal dari
              sistem VIRALINMAS termasuk dalam cakupan dukungan.
            </p>
            <p>
              <strong>Custom Work:</strong> Custom feature, perubahan
              flow, integrasi tambahan, atau request baru dapat
              dikenakan biaya terpisah.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>4. Lisensi Source Code</h2>
            <p>
              Source code yang dijual oleh VIRALINMAS Digital
              merupakan produk digital dengan ketentuan sebagai
              berikut:
            </p>
            <ul className={styles.list}>
              <li>Source code bersifat pembelian sekali bayar.</li>
              <li>Source code diberikan kepada pembeli setelah
                pembayaran dikonfirmasi.</li>
              <li>Pembeli dapat menggunakan source code tanpa
                batas untuk project atau bot milik sendiri.</li>
              <li>Pembeli boleh memodifikasi source code sesuai
                kebutuhan sendiri.</li>
              <li><strong>Dilarang</strong> menjual ulang source
                code asli VIRALINMAS.</li>
              <li><strong>Dilarang</strong> membagikan atau
                mendistribusikan source code asli kepada pihak
                ketiga.</li>
              <li><strong>Dilarang</strong> menjadikan source
                code VIRALINMAS sebagai template atau source yang
                dijual kembali.</li>
            </ul>
          </article>

          <article className={styles.sectionCard}>
            <h2>5. Ketentuan Support</h2>
            <p>
              <strong>Source Code:</strong> Dukungan teknis
              tersedia selama 14 hari setelah pembayaran. Cakupan
              dukungan meliputi instalasi, konfigurasi dasar, dan
              bug pada source code yang diterima. Custom feature
              atau modifikasi baru tidak termasuk dalam dukungan
              gratis. Update atau pengembangan berikutnya dapat
              dikenakan biaya sesuai pekerjaan.
            </p>
            <p>
              <strong>Rental:</strong> Dukungan teknis mencakup
              instalasi, konfigurasi, dan pemeliharaan selama
              masa rental aktif. Detail dukungan diatur dalam
              ketentuan rental di atas.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>6. Suspend dan Akhir Sewa</h2>
            <p>
              Setelah masa rental berakhir, layanan dapat dinonaktifkan
              sampai pelanggan memperpanjang sewa. VIRALINMAS Digital
              berhak menangguhkan akses ke layanan jika sewa tidak
              diperpanjang.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>7. Pembayaran dan Refund</h2>
            <p>
              Detail mengenai kebijakan pembayaran dan refund diatur
              secara terpisah dalam <Link href="/refund-policy">
              Kebijakan Refund</Link>. Secara umum:
            </p>
            <ul className={styles.list}>
              <li>Refund penuh untuk rental dapat diberikan jika
                VIRALINMAS tidak dapat mengaktifkan layanan yang
                sudah dibayar.</li>
              <li>Setelah layanan berhasil diaktifkan, pembayaran
                rental pada dasarnya tidak dapat direfund.</li>
              <li>Untuk source code, pembayaran pada dasarnya tidak
                dapat direfund setelah source dikirim.</li>
            </ul>
          </article>

          <article className={styles.sectionCard}>
            <h2>8. Pembatasan Penggunaan</h2>
            <p>
              Pelanggan dilarang menggunakan layanan atau source
              code VIRALINMAS untuk:
            </p>
            <ul className={styles.list}>
              <li>Aktivitas ilegal atau melanggar hukum yang berlaku.</li>
              <li>Mengirimkan spam atau konten yang tidak diinginkan
                melalui bot.</li>
              <li>Mengganggu layanan atau sistem pengguna lain.</li>
              <li>Mencoba mengakses data atau sistem yang tidak
                berwenang.</li>
            </ul>
          </article>

          <article className={styles.sectionCard}>
            <h2>9. Perubahan Syarat</h2>
            <p>
              VIRALINMAS Digital dapat mengubah syarat dan ketentuan
              ini dari waktu ke waktu. Perubahan akan dicerminkan di
              halaman ini. Penggunaan lanjutan setelah perubahan berarti
              penerimaan terhadap syarat yang telah diperbarui.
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
