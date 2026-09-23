import Link from "next/link";
import { PublicShell } from "@/components/public-shell";
import homeStyles from "../page.module.css";
import styles from "./page.module.css";

const REVISION_DATE = "23 September 2026";

export default function RefundPolicyPage() {
  return (
    <PublicShell>
      <section className={homeStyles.hero}>
        <div className={homeStyles.heroContent}>
          <div className={homeStyles.eyebrow}>
            <span aria-hidden="true">💰</span>
            <span>Kebijakan Refund</span>
          </div>
          <h1>Kebijakan Refund VIRALINMAS Digital</h1>
          <p className={homeStyles.heroSubtitle}>
            Kebijakan ini mengatur kondisi di mana refund dapat
            diberikan untuk layanan rental maupun pembelian source
            code VIRALINMAS Digital.
          </p>
        </div>
      </section>

      <section className={homeStyles.section}>
        <div className={styles.container}>
          <article className={styles.sectionCard}>
            <h2>1. Ketentuan Umum</h2>
            <p>
              VIRALINMAS Digital berkomitmen untuk memberikan
              pelayanan terbaik. Refund hanya diberikan dalam
              kondisi tertentu sesuai kebijakan di bawah ini.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>2. Refund untuk Layanan Rental</h2>
            <p>
              <strong>Refund penuh dapat diberikan apabila
              VIRALINMAS tidak dapat mengaktifkan layanan
              yang telah dibayar.</strong> Ini mencakup
              situasi di mana layanan tidak dapat dijalankan
              karena kesalahan atau kegagalan dari pihak
              VIRALINMAS.
            </p>
            <p>
              <strong>Setelah layanan berhasil diaktifkan,
              pembayaran rental pada dasarnya tidak dapat
              direfund.</strong>
            </p>
            <p>
              <strong>Gangguan sementara, maintenance, atau
              gangguan pihak ketiga tidak otomatis menjadi
              dasar refund.</strong> VIRALINMAS berusaha
              menjaga ketersediaan layanan, namun tidak
              menjamin uptime absolut.
            </p>
            <p>
              <strong>Jika kegagalan serius dari sisi
              VIRALINMAS membuat layanan tidak dapat
              digunakan dalam waktu wajar,</strong>
              penyelesaian dapat berupa perpanjangan masa
              aktif atau refund sesuai kondisi.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>3. Refund untuk Pembelian Source Code</h2>
            <p>
              <strong>Source code adalah produk digital.</strong>
              Setelah source code dikirim atau akses diberikan,
              pembayaran pada dasarnya tidak dapat direfund.
            </p>
            <p>
              <strong>Refund dapat diberikan bila source code
              rusak atau tidak sesuai deskripsi produk dan
              VIRALINMAS tidak dapat memperbaikinya.</strong>
              Ini termasuk situasi di mana source code yang
              diterima tidak berfungsi sesuai dengan yang
              dijelaskan dalam daftar produk dan upaya
              perbaikan oleh VIRALINMAS tidak berhasil.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>4. Cara Mengajukan Refund</h2>
            <p>
              Untuk mengajukan refund, hubungi VIRALINMAS
              melalui halaman <Link href="/contact">
              Kontak</Link>. Jelaskan situasi Anda
              beserta bukti yang relevan. VIRALINMAS akan
              meninjau setiap pengajuan secara individual
              dan memberikan keputusan secepat mungkin.
            </p>
          </article>

          <article className={styles.sectionCard}>
            <h2>5. Ketentuan Lainnya</h2>
            <p>
              Keputusan refund merupakan wewenang VIRALINMAS
              Digital berdasarkan penilaian terhadap setiap
              kasus secara individu. VIRALINMAS Digital
              berhak menolak pengajuan refund yang tidak
              memenuhi ketentuan di atas.
            </p>
            <p>
              Kebijakan ini berlaku efektif sejak tanggal
              penerbitan dan dapat diperbarui tanpa
              pemberitahuan khusus. Versi terbaru akan
              selalu tersedia di halaman ini.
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
