"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

import { AdminContentLoading } from "@/components/admin-content-loading";
import { AppShell } from "@/components/app-shell";

export default function LegacyPaymentManageRedirect() {
  const router = useRouter();

  useEffect(() => {
    router.replace("/admin/payment/package-management");
  }, [router]);

  return (
    <AppShell
      user={null}
      title="Package Management"
      subtitle="Kelola paket VIP Payment Bot · OWNER only"
    >
      <AdminContentLoading label="Package Management" rows={4} />
    </AppShell>
  );
}
