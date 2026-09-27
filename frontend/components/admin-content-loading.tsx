"use client";

/* Shared content-area-only loading primitive for the admin/operations shell.
   It renders inside <AppShell> children so sidebar/topbar/navigation context
   stays mounted while page data is being fetched. */

type AdminContentLoadingProps = {
  label?: string;
  rows?: number;
};

export function AdminContentLoading({ label, rows = 3 }: AdminContentLoadingProps) {
  const skeletonRows = Array.from({ length: rows }, (_, index) => index);
  const text = label ? ` ${label}` : "";

  return (
    <div className="contentLoading" role="status" aria-live="polite" aria-label={`Memuat${text}`}>
      <div className="skeletonGrid" aria-hidden="true">
        {skeletonRows.map((row) => (
          <div key={row} className="skeletonRow" />
        ))}
      </div>
      <span className="loadingInline">
        <span className="spinner" aria-hidden="true" />
        {`Memuat${text}...`}
      </span>
    </div>
  );
}
