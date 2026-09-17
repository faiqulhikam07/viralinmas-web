import { redirect } from "next/navigation";

// Legacy public store route — canonical location is /products/payment-bot
// (see next.config.ts redirects). Kept as a redirect page so the old URL
// never renders a divergent product page.
export default function LegacyPaymentBotStorePage() {
  redirect("/products/payment-bot");
}
