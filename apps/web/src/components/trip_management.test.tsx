import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ComparePanel, isSnapshotStale } from "./ComparePanel";
import { DashboardTabs } from "./DashboardTabs";

describe("Phase 15 trip management UI", () => {
  it("renders ComparePanel with 2-3 items and flags stale snapshots", () => {
    const staleDate = new Date(Date.now() - 10 * 60 * 1000).toISOString();
    const freshDate = new Date().toISOString();
    expect(isSnapshotStale(staleDate, 300)).toBe(true);
    expect(isSnapshotStale(freshDate, 300)).toBe(false);

    const html = renderToStaticMarkup(
      <ComparePanel
        items={[
          { id: "1", trip_id: "t1", kind: "hotels", snapshot: { title: "Hotel A", price: 4500, source: "simulated", fetched_at: staleDate }, created_at: staleDate },
          { id: "2", trip_id: "t1", kind: "hotels", snapshot: { title: "Hotel B", price: 6200, source: "live", fetched_at: freshDate }, created_at: freshDate },
        ]}
        onRefresh={vi.fn()}
        onRemove={vi.fn()}
      />
    );
    expect(html).toContain("Hotel A");
    expect(html).toContain("Hotel B");
    expect(html).toContain("Stale");
    expect(html).toContain("Refresh");
  });

  it("renders DashboardTabs with Re-plan, Export Summary, and TripSummaryCard", () => {
    const html = renderToStaticMarkup(
      <DashboardTabs
        dashboard={{
          trip: { id: "t1", user_id: "u1", title: "Goa Trip", destination: "Goa", status: "planned", currency: "INR" },
          items: [],
          bookings: [
            {
              id: "b1",
              trip_id: "t1",
              item_id: null,
              provider: "MakeMyTrip",
              provider_ref: "MMT123",
              status: "confirmed_by_user",
              price: "5500.00",
              currency: "INR",
              voucher: { recorded_by_user: true, title: "Flight" },
              policy: {},
              created_at: new Date().toISOString(),
            },
          ],
          budget: {
            budget_total: "20000.00",
            planned: "0.00",
            booked: "5500.00",
            remaining: "14500.00",
            over_budget: false,
            by_category: { transport: "5500.00" },
            currency: "INR",
          },
          events: [],
        }}
        token="tok"
        activeDay={0}
        onSelectDay={vi.fn()}
        selectedItemId={null}
        onSelectItem={vi.fn()}
        onReplan={vi.fn()}
      />
    );
    expect(html).toContain("Re-plan");
    expect(html).toContain("Export Summary");
    expect(html).toContain("1 confirmed");
  });
});
