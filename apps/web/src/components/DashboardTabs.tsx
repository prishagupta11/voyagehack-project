import { useState, type FormEvent } from "react";
import {
  openTripExport,
  openVoucher,
  type BookingRecord,
  type DashboardResponse,
  type ExpenseRecord,
  type TripItemRecord,
} from "../lib/api";
import { formatInr, type TripContext } from "../lib/formatTripContext";
import { ComparePanel } from "./ComparePanel";
import { ItineraryPanel } from "./ItineraryPanel";
import { TripMap } from "./TripMap";
import { TripSummaryCard } from "./TripSummaryCard";

type TripTab = "overview" | "itinerary" | "compare" | "bookings" | "budget";

interface DashboardTabsProps {
  dashboard: DashboardResponse;
  liveContext?: TripContext | null;
  token: string | null;
  activeDay: number;
  onSelectDay: (day: number) => void;
  selectedItemId: string | null;
  onSelectItem: (item: TripItemRecord | null) => void;
  itineraryWarnings?: string[];
  onMoveItem?: (itemId: string, dayIndex: number, orderIndex: number) => void;
  onRemoveItem?: (itemId: string) => void;
  onUpdateTimes?: (itemId: string, startIso: string | null, endIso: string | null) => void;
  onSearchAddPlace?: (query: string, dayIndex: number) => void;
  onRefreshShortlist?: (id: string) => void;
  onRemoveShortlist?: (id: string) => void;
  onReplan?: () => void;
  onAddExpense?: (payload: { category: ExpenseRecord["category"]; amount: number; note: string; kind: "planned" | "spent" }) => void;
  onPromptAssistant?: (prompt: string) => void;
}

export function DashboardTabs({
  dashboard,
  liveContext,
  token,
  activeDay,
  onSelectDay,
  selectedItemId,
  onSelectItem,
  itineraryWarnings = [],
  onMoveItem,
  onRemoveItem,
  onUpdateTimes,
  onSearchAddPlace,
  onRefreshShortlist,
  onRemoveShortlist,
  onReplan,
  onAddExpense,
  onPromptAssistant,
}: DashboardTabsProps) {
  const [tab, setTab] = useState<TripTab>("overview");
  const [voucherErr, setVoucherErr] = useState<string | null>(null);
  const [expCat, setExpCat] = useState<ExpenseRecord["category"]>("food");
  const [expAmt, setExpAmt] = useState("");
  const [expNote, setExpNote] = useState("");
  const [expKind, setExpKind] = useState<"planned" | "spent">("spent");

  const { trip, items, bookings, budget, events, shortlist = [], expenses = [] } = dashboard;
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

  function submitExpense(e: FormEvent) {
    e.preventDefault();
    const num = Number(expAmt);
    if (!onAddExpense || Number.isNaN(num) || num < 0) return;
    onAddExpense({ category: expCat, amount: num, note: expNote.trim(), kind: expKind });
    setExpAmt("");
    setExpNote("");
  }

  const groupedBookings = new Map<string, BookingRecord[]>();
  for (const b of bookings) {
    const grp = groupedBookings.get(b.status) ?? [];
    grp.push(b);
    groupedBookings.set(b.status, grp);
  }

  return (
    <div className="space-y-4">
      {disruptions.length > 0 && (
        <div role="alert" className="rounded-card border border-warn bg-warn-soft p-3 text-xs text-warn">
          <strong>Disruption alert:</strong>{" "}
          {disruptions[disruptions.length - 1].kind.replace("disruption_", "").replace(/_/g, " ")} — check chat for recovery options.
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        {onReplan && (
          <button
            type="button"
            onClick={onReplan}
            className="rounded-input border border-accent bg-panel px-2.5 py-1 text-xs font-medium text-accent hover:bg-accent-soft"
          >
            Re-plan
          </button>
        )}
        {token && (
          <button
            type="button"
            onClick={() => void openTripExport(token, trip.id)}
            className="rounded-input border border-border bg-surface px-2.5 py-1 text-xs font-medium text-ink hover:bg-subtle"
          >
            Export Summary
          </button>
        )}
      </div>

      <TripSummaryCard
        context={liveContext ?? (dashboard as { context?: TripContext }).context ?? trip.context}
        bookingCount={bookings.length}
        confirmedCount={bookings.filter((b) => b.status === "confirmed" || b.status === "confirmed_by_user").length}
        onPromptAssistant={(p) => onPromptAssistant?.(p)}
      />

      <div className="flex flex-wrap gap-1 border-b border-hairline pb-2" role="tablist">
        {(["overview", "itinerary", "compare", "bookings", "budget"] as TripTab[]).map((t) => (
          <button
            key={t}
            type="button"
            role="tab"
            aria-selected={tab === t}
            onClick={() => setTab(t)}
            className={`rounded-input px-2.5 py-1.5 text-xs font-medium capitalize ${
              tab === t ? "bg-accent text-on-accent" : "bg-surface text-muted hover:text-ink"
            }`}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "overview" && (
        <div className="space-y-3 rounded-card border border-hairline bg-surface p-4 text-xs">
          <div className="flex items-center justify-between">
            <span className="text-sm font-semibold text-ink">{trip.title}</span>
            <span className="rounded-pill bg-panel px-2 py-0.5 font-medium capitalize text-ink">{trip.status}</span>
          </div>
          <p className="text-ink">
            {items.length === 0
              ? "Ask the assistant to recommend destinations or build an itinerary."
              : bookings.length === 0
              ? "Review your itinerary or shortlist and record or propose bookings."
              : "Your bookings are tracked under the Bookings tab."}
          </p>
        </div>
      )}

      {tab === "itinerary" && (
        <div className="space-y-4">
          <TripMap
            items={items.filter((i) => i.day_index === activeDay)}
            shortlist={shortlist}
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
            warnings={itineraryWarnings}
            onMoveItem={onMoveItem}
            onRemoveItem={onRemoveItem}
            onUpdateTimes={onUpdateTimes}
            onSearchAddPlace={onSearchAddPlace}
          />
        </div>
      )}

      {tab === "compare" && (
        <ComparePanel
          items={shortlist}
          onRefresh={(id) => onRefreshShortlist?.(id)}
          onRemove={(id) => onRemoveShortlist?.(id)}
        />
      )}

      {tab === "bookings" && (
        <div className="space-y-3">
          {voucherErr && (
            <div role="alert" className="rounded-card border border-err bg-err-soft p-2.5 text-xs text-err">
              {voucherErr}
            </div>
          )}
          {bookings.length === 0 ? (
            <div className="rounded-card border border-hairline bg-surface p-4 text-xs text-muted">
              No bookings yet. Use &ldquo;I booked this&rdquo; on external options or approve a booking proposal.
            </div>
          ) : (
            Array.from(groupedBookings.entries()).map(([grpStatus, list]) => (
              <div key={grpStatus} className="space-y-2">
                <h4 className="text-xs font-semibold uppercase tracking-wide text-muted">
                  {grpStatus.replace(/_/g, " ")} ({list.length})
                </h4>
                {list.map((b) => {
                  const isExternal = b.status === "confirmed_by_user" || Boolean(b.voucher?.recorded_by_user);
                  const providerUrl = b.voucher?.provider_url ? String(b.voucher.provider_url) : null;
                  return (
                    <div key={b.id} className="rounded-card border border-hairline bg-surface p-3 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-ink">{String(b.voucher?.title || b.provider_ref)}</span>
                        <span className={`rounded-pill px-2 py-0.5 text-[11px] font-medium ${isExternal ? "bg-accent-soft text-accent-ink" : "bg-ok-soft text-ok"}`}>
                          {isExternal ? "Recorded by you" : b.status}
                        </span>
                      </div>
                      <p className="mt-1 text-muted">
                        Provider: {b.provider} · Ref: {b.provider_ref} · {formatInr(b.price, b.currency)}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {!isExternal && (
                          <button type="button" onClick={() => void handleViewVoucher(b.id)} className="font-medium text-accent underline">
                            View Voucher
                          </button>
                        )}
                        {providerUrl && (
                          <a href={providerUrl} target="_blank" rel="noopener noreferrer" className="font-medium text-accent underline">
                            Provider page
                          </a>
                        )}
                      </div>
                    </div>
                  );
                })}
              </div>
            ))
          )}
        </div>
      )}

      {tab === "budget" && (
        <div className="space-y-3 text-xs">
          {budget.over_budget && (
            <div role="alert" className="rounded-card border border-err bg-err-soft p-3 font-medium text-err">
              Over budget! Booked + spent ({formatInr(budget.booked, budget.currency)}) exceeds budget ({formatInr(budget.budget_total, budget.currency)}).
            </div>
          )}
          <div className="grid grid-cols-2 gap-2">
            <div className="rounded-card border border-hairline bg-surface p-3">
              <p className="text-muted">Budget</p>
              <p className="mt-1 text-sm font-semibold text-ink">
                {budget.budget_total ? formatInr(budget.budget_total, budget.currency) : "Not set"}
              </p>
            </div>
            <div className="rounded-card border border-hairline bg-surface p-3">
              <p className="text-muted">Spent / Booked</p>
              <p className="mt-1 text-sm font-semibold text-ink">{formatInr(budget.booked, budget.currency)}</p>
            </div>
            <div className="rounded-card border border-hairline bg-surface p-3">
              <p className="text-muted">Planned</p>
              <p className="mt-1 text-sm font-semibold text-ink">{formatInr(budget.planned, budget.currency)}</p>
            </div>
            <div className="rounded-card border border-hairline bg-surface p-3">
              <p className="text-muted">Remaining</p>
              <p className="mt-1 text-sm font-semibold text-ink">
                {budget.remaining !== null ? formatInr(budget.remaining, budget.currency) : "—"}
              </p>
            </div>
          </div>

          {categories.length > 0 && (
            <div className="rounded-card border border-hairline bg-surface p-3">
              <p className="mb-2 font-semibold text-ink">By Category</p>
              <svg width="100%" height={categories.length * 28} role="img" aria-label="Spending by category chart">
                {categories.map(([cat, val], i) => {
                  const pct = Math.min(100, Math.round((Number(val) / maxCat) * 100));
                  const y = i * 28;
                  return (
                    <g key={cat} transform={`translate(0, ${y})`}>
                      <text x="0" y="14" fontSize="11" fill="currentColor" className="fill-ink capitalize">{cat}</text>
                      <rect x="76" y="4" width="160" height="12" rx="4" className="fill-subtle" />
                      <rect x="76" y="4" width={Math.max(4, Math.round((pct / 100) * 160))} height="12" rx="4" className="fill-accent" />
                      <text x="244" y="14" fontSize="11" className="fill-muted">{formatInr(val, budget.currency)}</text>
                    </g>
                  );
                })}
              </svg>
            </div>
          )}

          {onAddExpense && (
            <form onSubmit={submitExpense} className="grid grid-cols-2 gap-1.5 rounded-card border border-hairline bg-surface p-3">
              <select value={expCat} onChange={(e) => setExpCat(e.target.value as ExpenseRecord["category"])} className="rounded-input border border-border bg-panel px-2 py-1 text-ink">
                <option value="transport">Transport</option>
                <option value="stay">Stay</option>
                <option value="food">Food</option>
                <option value="activity">Activity</option>
                <option value="other">Other</option>
              </select>
              <select value={expKind} onChange={(e) => setExpKind(e.target.value as "planned" | "spent")} className="rounded-input border border-border bg-panel px-2 py-1 text-ink">
                <option value="spent">Spent</option>
                <option value="planned">Planned</option>
              </select>
              <input type="number" min={0} required placeholder="Amount" value={expAmt} onChange={(e) => setExpAmt(e.target.value)} className="rounded-input border border-border bg-panel px-2 py-1 text-ink" />
              <input placeholder="Note" value={expNote} onChange={(e) => setExpNote(e.target.value)} className="rounded-input border border-border bg-panel px-2 py-1 text-ink" />
              <button type="submit" className="col-span-2 rounded-input bg-accent py-1.5 font-medium text-on-accent">
                Add expense ({expenses.length} recorded)
              </button>
            </form>
          )}
        </div>
      )}
    </div>
  );
}
