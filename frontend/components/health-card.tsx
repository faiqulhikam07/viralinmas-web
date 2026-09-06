"use client";

import { useEffect, useState } from "react";

import { getHealth, type HealthResponse } from "@/lib/api";

export function HealthCard() {
  const [health, setHealth] = useState<HealthResponse["data"] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    getHealth(controller.signal)
      .then((result) => {
        setHealth(result.data);
        setError(null);
      })
      .catch((reason: unknown) => {
        if (reason instanceof DOMException && reason.name === "AbortError") return;
        setError("Backend belum dapat dihubungi");
      });

    return () => controller.abort();
  }, []);

  return (
    <section className="card">
      <div className="cardHeader">
        <div>
          <p className="eyebrow">SYSTEM HEALTH</p>
          <h2>Foundation Status</h2>
        </div>
        <span className={`statusDot ${health?.status === "ok" ? "online" : "warning"}`} />
      </div>

      {!health && !error ? <p className="muted">Checking FastAPI...</p> : null}
      {error ? <p className="errorText">{error}</p> : null}

      {health ? (
        <div className="healthGrid">
          <div>
            <span className="label">API</span>
            <strong>{health.status === "ok" ? "Online" : "Degraded"}</strong>
          </div>
          <div>
            <span className="label">Database</span>
            <strong>{health.database.status === "ok" ? "Connected" : "Unavailable"}</strong>
          </div>
          <div>
            <span className="label">Environment</span>
            <strong>{health.environment}</strong>
          </div>
        </div>
      ) : null}
    </section>
  );
}
