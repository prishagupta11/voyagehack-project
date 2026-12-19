import { useState } from "react";
import { openVoucher, type DashboardResponse, type TripItemRecord } from "../lib/api";
import { formatTripContext, type TripContext } from "../lib/formatTripContext";
import { ItineraryPanel } from "./ItineraryPanel";
import { TripMap } from "./TripMap";

type TripTab = "overview" | "itinerary" | "bookings" | "budget";

interface DashboardTabsProps {
  dashboard: DashboardResponse;
  token: string | null;
  activeDay: number;
  onSelectDay: (day: number) => void;
  selectedItemId: string | null;
  onSelectItem: (item: TripItemRecord | null) => void;
}

export function DashboardTabs({
  dashboard,
  token,
  activeDay,
  onSelectDay,
  selectedItemId,
  onSelectItem,
}: DashboardTabsProps) {
  const [tab, setTab] = useState<TripTab>("overview");
  const [voucherErr, setVoucherErr] = useState<string | null>(null);
  const { trip, items, bookings, budget, events } = dashboard;
  const disruptions = events.filter((e) => e.kind.startsWith("disruption_"));

  const categories = Object.entries(budget.by_category);
  const maxCat = Math.max(1, ...categories.map(([, v]) => Number(v)));

  async function handleViewVoucher(bookingId: string) {
    if (!token) return;
    setVoucherErr(null);
    try {
      await openVoucher(token, bookingId);
    } catch (err: unknown) {
      setVoucherErr(err instanceof Error ? err.message : "Could not open voucher");
    }
  }

  return (
    <div className="space-y-4">
      {disruptions.length > 0 && (
        <div
          role="alert"
          className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-warn"
        >
          <strong>Disruption alert:</strong>{" "}
          {disruptions[disruptions.length - 1].kind.replace("disruption_", "").replace(/_/g, " ")} —
          check chat for recovery options.
        </div>
      )}
      <div className="flex flex-wrap gap-1 border-b border-border pb-2" role="tablist">
        {(["overview", "itinerary", "bookings", "budget"] as TripTab[]).map((t) => (
          <button
            key={t}
            type="button"
            role="tab"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            className={`rounded-md px-3 py-1.5 text-xs font-medium capitalize ${
              tab === t ? "bg-accent text-white" : "bg-surface text-muted hover:text-ink"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "overview" && (() => {
        const ctx: TripContext = (dashboard as { context?: TripContext }).context ?? trip.context ?? {
          destination: trip.destination,
          start_date: trip.start_date,
          end_date: trip.end_date,
          budget: { amount: trip.budget_total, currency: trip.currency },
        };
        const formatted = formatTripContext(ctx);
        return (
          <div className="space-y-3 rounded-lg border border-border bg-surface p-4 text-xs">
            <div className="flex items-center justify-between">
              <span className="text-sm font-semibold text-ink">{trip.title}</span>
              <span className="rounded-full bg-panel px-2 py-0.5 font-medium capitalize text-ink">
                {trip.status}
              </span>
            </div>
            <dl className="grid grid-cols-2 gap-2 text-muted">
              <div>
                <dt className="font-medium text-ink">Route</dt>
                <dd>{formatted.route}</dd>
              </div>
              <div>
                <dt className="font-medium text-ink">Dates</dt>
                <dd>{formatted.dates}</dd>
              </div>
              <div>
                <dt className="font-medium text-ink">Travellers</dt>
                <dd>{formatted.travellers}</dd>
              </div>
              <div>
                <dt className="font-medium text-ink">Budget</dt>
                <dd>{formatted.budget}</dd>
              </div>
            </dl>
            {formatted.preferences && (
              <p className="text-muted">Preferences: {formatted.preferences}</p>
            )}
            <p className="text-ink">
            Next steps:{" "}
            {items.length === 0
              ? "Ask the assistant to recommend destinations or build an itinerary."
              : bookings.length === 0
              ? "Review your itinerary and ask the assistant to propose bookings."
              : "Your bookings are tracked under the Bookings tab."}
          </p>
          {events.length > 0 && (
            <div className="border-t border-border pt-2">
              <p className="font-semibold text-ink">Recent Trip Events</p>
              <ul className="mt-1 space-y-1 text-muted">
                {events.slice(-5).reverse().map((ev) => (
                  <li key={ev.id}>
                    <span className="font-medium text-ink">{ev.kind}</span> ·{" "}
                    {new Date(ev.created_at).toLocaleTimeString([], {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </li>
                ))}
              </ul>
              </div>
            )}
          </div>
        );
      })()}

      {tab === "itinerary" && (
        <div className="space-y-4">
          <TripMap
            items={items.filter((i) => i.day_index === activeDay)}
            selectedItemId={selectedItemId}
            onSelectItem={(item) => onSelectItem(item)}
          />
          <ItineraryPanel
            items={items}
            activeDay={activeDay}
            onSelectDay={(day) => {
              onSelectDay(day);
              onSelectItem(null);
            }}
            selectedItemId={selectedItemId}
            onSelectItem={(item) => onSelectItem(item)}
          />
        </div>
      )}

      {tab === "bookings" && (
        <div className="space-y-3">
          {voucherErr && <p className="text-xs text-err">{voucherErr}</p>}
          {bookings.length === 0 ? (
            <p className="rounded-lg border border-border bg-surface p-4 text-xs text-muted">
              No bookings yet. Approve a booking proposal in chat to create a confirmed booking.
            </p>
          ) : (
            bookings.map((b) => (
              <div
                key={b.id}
                className="rounded-lg border border-border bg-surface p-3 text-xs space-y-1.5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-ink">
                    {String(b.voucher?.title || b.provider_ref)}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <span className="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-warn">
                      Simulated
                    </span>
                    <span className="rounded bg-panel px-1.5 py-0.5 font-medium capitalize text-ink">
                      {b.status}
                    </span>
                  </div>
                </div>
                <p className="text-muted">Ref: {b.provider_ref}</p>
                <p className="font-medium text-ink">
                  Price: {b.price} {b.currency}
                </p>
                <p className="text-muted">
                  Policy: {String(b.policy?.description || "Standard terms")}
                </p>
                <button
                  type="button"
                  onClick={() => void handleViewVoucher(b.id)}
                  className="mt-1 rounded-md border border-border bg-panel px-2.5 py-1 font-medium text-accent hover:bg-slate-100"
                >
                  View voucher
                </button>
              </div>
            ))
          )}
        </div>
      )}

      {tab === "budget" && (
        <div className="space-y-4 text-xs">
          {budget.over_budget && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-3 font-medium text-err">
              Warning: Booked spend ({budget.booked} {budget.currency}) exceeds your budget (
              {budget.budget_total} {budget.currency}).
            </div>
          )}
          <div className="grid grid-cols-3 gap-2">
            <div className="rounded-lg border border-border bg-surface p-3">
              <p className="text-muted">Planned</p>
              <p className="mt-1 text-sm font-semibold text-ink">
                {budget.planned} {budget.currency}
              </p>
            </div>
            <div className="rounded-lg border border-border bg-surface p-3">
              <p className="text-muted">Booked</p>
              <p className="mt-1 text-sm font-semibold text-ink">
                {budget.booked} {budget.currency}
              </p>
            </div>
            <div className="rounded-lg border border-border bg-surface p-3">
              <p className="text-muted">Remaining</p>
              <p className="mt-1 text-sm font-semibold text-ink">
                {budget.remaining !== null ? `${budget.remaining} ${budget.currency}` : "No limit"}
              </p>
            </div>
          </div>

          {categories.length > 0 && (
            <div className="space-y-2 rounded-lg border border-border bg-surface p-3">
              <p className="font-semibold text-ink">By Category</p>
              {categories.map(([cat, val]) => {
                const pct = Math.min(100, Math.round((Number(val) / maxCat) * 100));
                return (
                  <div key={cat} className="space-y-1">
                    <div className="flex justify-between">
                      <span className="capitalize text-muted">{cat}</span>
                      <span className="font-medium text-ink">
                        {val} {budget.currency}
                      </span>
                    </div>
                    <div className="h-2 w-full rounded bg-panel">
                      <div className="h-2 rounded bg-accent" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
