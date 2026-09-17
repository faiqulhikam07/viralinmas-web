"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

export default function LegacyPaymentManageRedirect() {
  const router = useRouter();

  useEffect(() => {
    router.replace("/admin/payment/package-management");
  }, [router]);

  return (
    <main className="loadingPage">
      Mengalihkan ke Package Management...
    </main>
  );
}
