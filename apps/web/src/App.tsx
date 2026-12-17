import { useEffect, useState } from "react";
import { ensureAnonSession } from "./lib/supabase";

export interface HealthResponse {
  status: string;
  version: string;
}

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";
const HEALTH_TIMEOUT_MS = 5000;

async function fetchOnce(baseUrl: string): Promise<HealthResponse> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new Error("Request timed out")), HEALTH_TIMEOUT_MS);
  try {
    const res = await fetch(`${baseUrl}/health`, { signal: controller.signal });
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    return (await res.json()) as HealthResponse;
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchHealth(baseUrl = API_BASE): Promise<HealthResponse> {
  try {
    return await fetchOnce(baseUrl);
  } catch {
    return await fetchOnce(baseUrl);
  }
}

export function App() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [sessionStatus, setSessionStatus] = useState<string>("Initializing session...");

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((data) => {
        if (active) setHealth(data);
      })
      .catch((err: unknown) => {
        if (active) setError(err instanceof Error ? err.message : "Request failed");
      });
    ensureAnonSession()
      .then((session) => {
        if (!active) return;
        setSessionStatus(
          session ? `Signed in (${session.user.id.slice(0, 8)})` : "Supabase not configured"
        );
      })
      .catch((err: unknown) => {
        if (active) {
          setSessionStatus(err instanceof Error ? `Auth error (${err.message})` : "Auth error");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  const isOk = health?.status.toLowerCase() === "ok";

  return (
    <main className="min-h-screen bg-surface p-page text-ink">
      <section className="mx-auto max-w-md rounded-lg border border-slate-200 bg-white p-card shadow-sm">
        <h1 className="text-xl font-semibold text-ink">AI Travel Copilot</h1>
        <div className="mt-gap space-y-2 text-sm">
          {error ? (
            <p className="font-medium text-err">API status: Error ({error})</p>
          ) : health ? (
            <p className={isOk ? "font-medium text-ok" : "font-medium text-err"}>
              API status: {isOk ? "OK" : health.status} (v{health.version})
            </p>
          ) : (
            <p className="text-slate-500">Checking API status...</p>
          )}
          <p className="text-slate-600">Session: {sessionStatus}</p>
        </div>
      </section>
    </main>
  );
}
