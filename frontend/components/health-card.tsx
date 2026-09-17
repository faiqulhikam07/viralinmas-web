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

  const healthy = health?.status === "ok";

  return (
    <section className="card">
      <div className="cardHeader">
        <div>
          <p className="eyebrow">SYSTEM HEALTH</p>
          <h2>Foundation Status</h2>
        </div>
        {health ? (
          <span
            aria-hidden="true"
            className={healthy ? "statusDot online" : "statusDot degraded"}
          />
        ) : null}
      </div>

      {!health && !error ? (
        <p className="loadingInline">
          <span aria-hidden="true" className="spinner" />
          Checking FastAPI...
        </p>
      ) : null}

      {error ? <p className="errorText">{error}</p> : null}

      {health ? (
        <div className="healthGrid">
          <div>
            <span className="healthLabel">API</span>
            <strong>{healthy ? "Online" : "Degraded"}</strong>
          </div>
          <div>
            <span className="healthLabel">Database</span>
            <strong>{health.database.status === "ok" ? "Connected" : "Unavailable"}</strong>
          </div>
          <div>
            <span className="healthLabel">Environment</span>
            <strong>{health.environment}</strong>
          </div>
        </div>
      ) : null}
    </section>
  );
}
