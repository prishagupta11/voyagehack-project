import { describe, expect, it, vi } from "vitest";
import { fetchHealth } from "./App";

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
