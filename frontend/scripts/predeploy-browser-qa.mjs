import fs from "node:fs";
import path from "node:path";
import process from "node:process";

import { chromium } from "playwright";

const WEB_BASE = process.env.QA_WEB_BASE_URL ?? "http://127.0.0.1:3000";
const API_BASE = process.env.QA_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1";
const RUNTIME_FILE =
  process.env.QA_RUNTIME_FILE ?? "/tmp/viralinmas-predeploy-qa.json";
const OWNER_USERNAME = process.env.QA_OWNER_USERNAME ?? "";
const OWNER_PASSWORD = process.env.QA_OWNER_PASSWORD ?? "";
const RESULTS_DIR = path.resolve(
  process.env.QA_RESULTS_DIR ?? "qa-results",
);

function assert(condition, message) {
  if (!condition) throw new Error(message);
}

function runtimeCredentials() {
  const parsed = JSON.parse(fs.readFileSync(RUNTIME_FILE, "utf8"));
  assert(parsed.customer_session, "QA customer session tidak tersedia.");
  assert(parsed.other_customer_session, "QA other-customer session tidak tersedia.");
  assert(OWNER_USERNAME, "QA owner username tidak tersedia.");
  assert(OWNER_PASSWORD, "QA owner password tidak tersedia.");
  return parsed;
}

async function attachRuntimeGuards(page, label, failures) {
  page.on("pageerror", (error) => {
    failures.push(`${label}: pageerror: ${error.message}`);
  });
  page.on("console", (message) => {
    if (message.type() !== "error") return;

    const text = message.text();
    const expectedAnonymousAuthProbe =
      label === "anonymous" &&
      text ===
        "Failed to load resource: the server responded with a status of 401 (Unauthorized)";

    if (!expectedAnonymousAuthProbe) {
      failures.push(`${label}: console.error: ${text}`);
    }
  });
  page.on("response", (response) => {
    const expectedAnonymousAuthProbe =
      label === "anonymous" &&
      response.status() === 401 &&
      response.url() === `${API_BASE}/customer/me`;

    if (expectedAnonymousAuthProbe) return;

    if (response.status() >= 500) {
      failures.push(
        `${label}: unexpected HTTP ${response.status()} ${response.url()}`,
      );
    }
  });
}

async function gotoOk(page, url) {
  const response = await page.goto(url, { waitUntil: "domcontentloaded" });
  assert(response, `Tidak ada response untuk ${url}`);
  assert(
    response.status() < 500,
    `Route ${url} mengembalikan ${response.status()}`,
  );
}

async function apiJson(request, method, url, options = {}) {
  const response = await request.fetch(url, { method, ...options });
  const text = await response.text();
  let body = null;
  try {
    body = JSON.parse(text);
  } catch {
    // Keep body null; the assertion below will include raw status only.
  }
  return { response, body, text };
}

async function customerCookieContext(browser, token, viewport) {
  const context = await browser.newContext({ viewport });
  await context.addCookies([
    {
      name: "viralinmas_customer_session",
      value: token,
      domain: "127.0.0.1",
      path: "/",
      httpOnly: true,
      sameSite: "Lax",
    },
  ]);
  return context;
}

async function assertNoHorizontalOverflow(page, label) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
  );
  assert(!overflow, `${label}: body horizontal overflow terdeteksi.`);
}

async function createManualPayment(page, method) {
  await gotoOk(
    page,
    `${WEB_BASE}/checkout/payment-bot?offer=payment-bot-basic-rental`,
  );
  await page.getByRole("heading", { name: "Checkout" }).waitFor();
  await page
    .getByText(
      "Pembayaran manual tersedia hanya untuk offer asli yang diaktifkan OWNER. Katalog demo tidak dapat dibayar.",
    )
    .waitFor();

  const button = page.getByRole("button", { name: `${method} manual` });
  await button.waitFor();
  await button.click();

  const statusLink = page.getByRole("link", { name: "Lihat status" });
  await statusLink.waitFor({ timeout: 15_000 });
  const href = await statusLink.getAttribute("href");
  assert(href, `Link status ${method} tidak tersedia.`);
  const orderReference = decodeURIComponent(href.split("/").pop());

  await statusLink.click();
  await page.getByRole("heading", { name: "Status pembayaran" }).waitFor();

  const expectedInstruction =
    method === "QRIS"
      ? "QA ONLY - DO NOT PAY - QRIS TEST"
      : "QA ONLY - DO NOT PAY - DANA TEST";
  await page.getByText(expectedInstruction).waitFor();
  await page.getByText("Status bukti: AWAITING_PROOF").waitFor();

  return orderReference;
}

async function uploadProofAndGetPayment(page, context, orderReference) {
  const proofInput = page.locator("#payment-proof");
  await proofInput.waitFor();

  await proofInput.setInputFiles({
    name: "invalid.txt",
    mimeType: "text/plain",
    buffer: Buffer.from("not a payment proof"),
  });
  await page.getByRole("button", { name: "Kirim bukti" }).click();
  await page
    .getByText("Bukti harus PNG, JPEG, atau PDF (maksimal 2 MB).")
    .waitFor();

  const validPng = Buffer.from(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
    "base64",
  );
  await proofInput.setInputFiles({
    name: "qa-proof.png",
    mimeType: "image/png",
    buffer: validPng,
  });
  await page.getByRole("button", { name: "Kirim bukti" }).click();
  await page.getByText("Status bukti: Menunggu review OWNER").waitFor({
    timeout: 15_000,
  });

  const checkout = await apiJson(
    context.request,
    "GET",
    `${API_BASE}/checkout/${encodeURIComponent(orderReference)}`,
  );
  assert(
    checkout.response.status() === 200,
    `Checkout owner customer gagal dibaca: ${checkout.response.status()}`,
  );
  return checkout.body.data.payment_reference;
}

async function reviewPayment(ownerPage, action, ownerPassword) {
  await gotoOk(ownerPage, `${WEB_BASE}/admin/payments`);
  await ownerPage.getByText(/Menunggu review manual \(1\)/).waitFor({
    timeout: 15_000,
  });
  const reviewLink = ownerPage.getByRole("link", { name: "Tinjau bukti" }).first();
  await reviewLink.click();
  await ownerPage.getByRole("heading", { name: "Review pembayaran manual" }).waitFor();

  const [download] = await Promise.all([
    ownerPage.waitForEvent("download"),
    ownerPage.getByRole("button", { name: "Unduh bukti" }).click(),
  ]);
  assert(
    download.suggestedFilename().endsWith(".png"),
    "Bukti manual tidak terunduh dengan tipe file PNG yang dikenali.",
  );

  await ownerPage
    .getByLabel("Alasan keputusan")
    .fill(action === "approve" ? "QA approval" : "QA rejection");
  await ownerPage.getByLabel("Password OWNER").fill(ownerPassword);
  await ownerPage
    .getByRole("button", { name: action === "approve" ? "Approve" : "Reject" })
    .click();

  const expected = action === "approve" ? "APPROVED" : "REJECTED";
  const paymentStatus = action === "approve" ? "PAID" : "FAILED";
  await ownerPage
    .getByText(new RegExp(`Bukti: ${expected}.*Payment: ${paymentStatus}`))
    .waitFor({ timeout: 15_000 });
}

async function countRentals(context) {
  const result = await apiJson(
    context.request,
    "GET",
    `${API_BASE}/customer/rentals`,
  );
  assert(
    result.response.status() === 200,
    `Rental list gagal: ${result.response.status()}`,
  );
  return result.body.data.length;
}

async function main() {
  fs.mkdirSync(RESULTS_DIR, { recursive: true });
  const runtime = runtimeCredentials();
  const failures = [];
  const browser = await chromium.launch({ headless: true });

  try {
    // Anonymous browser smoke: customer checkout must require Telegram login.
    const anonymous = await browser.newContext({
      viewport: { width: 1440, height: 900 },
    });
    const anonymousPage = await anonymous.newPage();
    await attachRuntimeGuards(anonymousPage, "anonymous", failures);
    await gotoOk(anonymousPage, `${WEB_BASE}/`);
    await gotoOk(anonymousPage, `${WEB_BASE}/products`);
    await gotoOk(
      anonymousPage,
      `${WEB_BASE}/checkout/payment-bot?offer=payment-bot-basic-rental`,
    );
    await anonymousPage
      .getByRole("heading", { name: "Masuk untuk melanjutkan" })
      .waitFor();
    await anonymousPage
      .getByRole("button", { name: "Login dengan Telegram" })
      .waitFor();
    await anonymous.close();

    const customer = await customerCookieContext(
      browser,
      runtime.customer_session,
      { width: 1440, height: 900 },
    );
    const customerPage = await customer.newPage();
    await attachRuntimeGuards(customerPage, "customer", failures);

    // QRIS happy path -> proof -> OWNER approval -> one rental entitlement.
    const qrisOrder = await createManualPayment(customerPage, "QRIS");
    const qrisPayment = await uploadProofAndGetPayment(
      customerPage,
      customer,
      qrisOrder,
    );

    // Ownership: another customer must not see order/payment.
    const other = await customerCookieContext(
      browser,
      runtime.other_customer_session,
      { width: 1280, height: 800 },
    );
    const otherCheckout = await apiJson(
      other.request,
      "GET",
      `${API_BASE}/checkout/${encodeURIComponent(qrisOrder)}`,
    );
    assert(
      otherCheckout.response.status() === 404,
      `Cross-customer checkout seharusnya 404, aktual ${otherCheckout.response.status()}`,
    );
    const otherPayment = await apiJson(
      other.request,
      "GET",
      `${API_BASE}/customer/payments/${encodeURIComponent(qrisPayment)}`,
    );
    assert(
      otherPayment.response.status() === 404,
      `Cross-customer payment seharusnya 404, aktual ${otherPayment.response.status()}`,
    );
    await other.close();

    const owner = await browser.newContext({
      viewport: { width: 1440, height: 900 },
      acceptDownloads: true,
    });
    const ownerPage = await owner.newPage();
    // The login page intentionally probes /auth/me first. An unauthenticated
    // browser correctly receives 401 and stays on the login form, so attach
    // runtime guards only after the OWNER session has been established.
    await gotoOk(ownerPage, `${WEB_BASE}/login`);
    await ownerPage.getByLabel("Email / Username").fill(OWNER_USERNAME);
    await ownerPage.getByLabel("Password").fill(OWNER_PASSWORD);
    await Promise.all([
      ownerPage.waitForURL(/\/admin(?:\/)?$/, { timeout: 15_000 }),
      ownerPage.getByRole("button", { name: "Login" }).click(),
    ]);
    await attachRuntimeGuards(ownerPage, "owner", failures);

    await reviewPayment(ownerPage, "approve", OWNER_PASSWORD);

    await customerPage
      .getByText("Pembayaran terverifikasi dan pesanan sudah berstatus PAID.")
      .waitFor({ timeout: 20_000 });
    assert(
      (await countRentals(customer)) === 1,
      "Approval QRIS harus menghasilkan tepat satu rental entitlement.",
    );

    // Replay approval through the canonical OWNER endpoint must remain exactly-once.
    const replay = await apiJson(
      owner.request,
      "POST",
      `${API_BASE}/commerce/manual-payments/${encodeURIComponent(qrisPayment)}/approve`,
      {
        data: {
          owner_password: OWNER_PASSWORD,
          reason: "QA approval replay",
        },
      },
    );
    assert(
      replay.response.status() === 200,
      `Replay approval gagal: ${replay.response.status()} ${replay.text}`,
    );
    assert(
      (await countRentals(customer)) === 1,
      "Replay approval menggandakan rental entitlement.",
    );

    // DANA reject path -> no second entitlement.
    const danaOrder = await createManualPayment(customerPage, "DANA");
    await uploadProofAndGetPayment(customerPage, customer, danaOrder);
    await reviewPayment(ownerPage, "reject", OWNER_PASSWORD);
    await customerPage
      .getByText("Pembayaran failed. Tidak ada status sukses yang dibuat oleh halaman ini.")
      .waitFor({ timeout: 20_000 });
    assert(
      (await countRentals(customer)) === 1,
      "Reject DANA tidak boleh menambah entitlement.",
    );

    // Customer portal / history runtime smoke.
    for (const route of ["/app", "/app/orders", "/app/payments", "/app/rentals"]) {
      await gotoOk(customerPage, `${WEB_BASE}${route}`);
      await assertNoHorizontalOverflow(customerPage, route);
    }

    // Owner queue must be empty after approve + reject.
    await gotoOk(ownerPage, `${WEB_BASE}/admin/payments`);
    await ownerPage.getByText("Menunggu review manual (0)").waitFor();

    // Responsive smoke on meaningful authenticated routes.
    const viewports = [
      ["desktop", 1440, 900],
      ["tablet", 768, 1024],
      ["mobile", 390, 844],
    ];
    for (const [name, width, height] of viewports) {
      await customerPage.setViewportSize({ width, height });
      await gotoOk(customerPage, `${WEB_BASE}/app`);
      await assertNoHorizontalOverflow(customerPage, `customer-${name}`);
      await customerPage.screenshot({
        path: path.join(RESULTS_DIR, `customer-${name}.png`),
        fullPage: true,
      });

      await ownerPage.setViewportSize({ width, height });
      await gotoOk(ownerPage, `${WEB_BASE}/admin/payments`);
      await assertNoHorizontalOverflow(ownerPage, `owner-${name}`);
      await ownerPage.screenshot({
        path: path.join(RESULTS_DIR, `owner-${name}.png`),
        fullPage: true,
      });
    }

    if (failures.length > 0) {
      throw new Error(
        `Browser runtime guard menemukan masalah:\n- ${failures.join("\n- ")}`,
      );
    }

    const summary = {
      verdict: "PASS",
      customer: {
        anonymous_login_gate: "PASS",
        qris_manual: "PASS",
        dana_manual: "PASS",
        proof_validation: "PASS",
        ownership: "PASS",
        paid_after_approval: "PASS",
        reject_no_entitlement: "PASS",
        portal_history_smoke: "PASS",
      },
      owner: {
        login: "PASS",
        review_queue: "PASS",
        proof_download: "PASS",
        approve: "PASS",
        reject: "PASS",
        approval_replay_exactly_once: "PASS",
      },
      responsive: ["1440x900", "768x1024", "390x844"],
      production_touched: false,
      vps_touched: false,
    };
    fs.writeFileSync(
      path.join(RESULTS_DIR, "summary.json"),
      JSON.stringify(summary, null, 2),
    );
    console.log("PREDEPLOY_BROWSER_QA_PASS");
    console.log(JSON.stringify(summary));
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error("PREDEPLOY_BROWSER_QA_FAIL");
  console.error(error instanceof Error ? error.stack : error);
  process.exitCode = 1;
});
