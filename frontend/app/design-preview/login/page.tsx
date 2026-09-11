"use client";

import Link from "next/link";
import { FormEvent } from "react";
import { PreviewThemeSwitcher, usePreviewTheme } from "@/components/design-preview/preview-theme";
import styles from "./page.module.css";

export default function DesignPreviewLogin() {
  const { mode, resolvedTheme, setMode } = usePreviewTheme();

  function submit(event: FormEvent) {
    event.preventDefault();
  }

  return (
    <main className={`${styles.loginPage} ${resolvedTheme === "dark" ? styles.themeDark : styles.themeLight}`}>
      <div className={styles.loginTop}><span className={styles.wordmark}><span>V</span> VIRALINMAS</span><PreviewThemeSwitcher mode={mode} setMode={setMode} /></div>
      <section className={styles.loginContent}>
        <div className={styles.loginIntro}><span className={styles.brandMark}>V</span><p>Owner Control Panel</p><h1>Sign in to continue</h1><span>Manage your workspace and keep operations moving.</span></div>
        <form className={styles.form} onSubmit={submit}>
          <label htmlFor="preview-email">Email</label>
          <input autoComplete="email" id="preview-email" placeholder="you@viralinmas.com" type="email" />
          <div className={styles.passwordLabel}><label htmlFor="preview-password">Password</label><button type="button">Forgot password?</button></div>
          <input autoComplete="current-password" id="preview-password" placeholder="Enter your password" type="password" />
          <button className={styles.continueButton} type="submit">Continue <span>→</span></button>
        </form>
        <p className={styles.staticNote}>Preview only · no authentication request is made</p>
        <Link className={styles.dashboardLink} href="/design-preview/dashboard">Open dashboard preview →</Link>
      </section>
      <footer className={styles.loginFooter}>VIRALINMAS internal workspace <span>·</span> Preview environment</footer>
    </main>
  );
}
