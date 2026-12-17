import { describe, expect, it, vi } from "vitest";
import { fetchHealth } from "./App";
import { ensureAnonSession } from "./lib/supabase";

describe("fetchHealth", () => {
  it("returns status and version from /health", async () => {
    const mockFetch = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ status: "ok", version: "0.1.0" }),
    });
    vi.stubGlobal("fetch", mockFetch);

    const data = await fetchHealth("http://localhost:8000");

    expect(mockFetch).toHaveBeenCalledWith(
      "http://localhost:8000/health",
      expect.objectContaining({ signal: expect.any(AbortSignal) })
    );
    expect(data).toEqual({ status: "ok", version: "0.1.0" });

    vi.unstubAllGlobals();
  });
});

describe("ensureAnonSession", () => {
  it("signs in anonymously when no session exists", async () => {
    const fakeSession = { user: { id: "anon-user-123" } };
    const mockClient = {
      auth: {
        getSession: vi.fn().mockResolvedValue({ data: { session: null }, error: null }),
        signInAnonymously: vi
          .fn()
          .mockResolvedValue({ data: { session: fakeSession }, error: null }),
      },
    };

    const session = await ensureAnonSession(mockClient as never);

    expect(mockClient.auth.signInAnonymously).toHaveBeenCalledTimes(1);
    expect(session).toEqual(fakeSession);
  });
});
