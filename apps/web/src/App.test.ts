import { describe, expect, it, vi } from "vitest";
import { fetchHealth, parseTripIdFromPath } from "./App";
import { computeItemsTotal, groupItemsByDay } from "./components/ItineraryPanel";
import type { TripItemRecord } from "./lib/api";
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

describe("ItineraryPanel helpers", () => {
  it("groups items by day and computes total cost", () => {
    const items: TripItemRecord[] = [
      {
        id: "1",
        trip_id: "t1",
        type: "activity",
        day_index: 1,
        order_index: 0,
        start_time: null,
        end_time: null,
        place_id: "p1",
        lat: 15.5,
        lng: 73.8,
        cost: "800.00",
        currency: "INR",
        source: "simulated",
        details: { title: "Fort" },
        status: "proposed",
      },
      {
        id: "2",
        trip_id: "t1",
        type: "transfer",
        day_index: 0,
        order_index: 0,
        start_time: null,
        end_time: null,
        place_id: "p0",
        lat: 15.49,
        lng: 73.82,
        cost: "1200.00",
        currency: "INR",
        source: "simulated",
        details: { title: "Transfer" },
        status: "proposed",
      },
    ];
    const grouped = groupItemsByDay(items);
    expect(grouped.get(0)?.length).toBe(1);
    expect(grouped.get(1)?.length).toBe(1);
    expect(computeItemsTotal(items)).toBe(2000);
  });
});

describe("parseTripIdFromPath", () => {
  it("extracts trip id from /trips/:id for refresh and deep links", () => {
    expect(parseTripIdFromPath("/trips/abc-123")).toBe("abc-123");
    expect(parseTripIdFromPath("/trips/abc-123/")).toBe("abc-123");
    expect(parseTripIdFromPath("/")).toBeNull();
  });
});
