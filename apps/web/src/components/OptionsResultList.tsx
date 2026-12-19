import { useMemo, useState } from "react";
import type { FocusTarget } from "../hooks/useChatStream";
import { OptionCard, type ExternalBookingDraft, type OptionCardProps } from "./OptionCard";

interface OptionsResultListProps {
  title?: string;
  items: OptionCardProps[];
  providerErrors?: Array<{ provider: string; message: string }>;
  focusedId?: string | null;
  onFocusItem?: (target: FocusTarget) => void;
  onSaveOption?: (item: OptionCardProps) => void;
  onRecordBooking?: (draft: ExternalBookingDraft) => void;
  onRefresh?: () => void;
}

export function OptionsResultList({
  title,
  items,
  providerErrors = [],
  focusedId,
  onFocusItem,
  onSaveOption,
  onRecordBooking,
  onRefresh,
}: OptionsResultListProps) {
  const [sortBy, setSortBy] = useState<"price" | "duration">("price");
  const [maxStops, setMaxStops] = useState<"all" | "0" | "1">("all");
  const [maxPrice, setMaxPrice] = useState<string>("");

  const filtered = useMemo(() => {
    const cap = maxPrice.trim() ? Number(maxPrice) : null;
    return items
      .filter((it) => {
        if (maxStops !== "all" && it.stops != null && it.stops > Number(maxStops)) return false;
        if (cap !== null && !Number.isNaN(cap) && it.price != null && Number(it.price) > cap) return false;
        return true;
      })
      .sort((a, b) => {
        if (sortBy === "duration") {
          return (a.duration_minutes ?? 99999) - (b.duration_minutes ?? 99999);
        }
        return Number(a.price ?? 9999999) - Number(b.price ?? 9999999);
      });
  }, [items, sortBy, maxStops, maxPrice]);

  if (items.length === 0) {
    return (
      <div className="rounded-card border border-hairline bg-subtle p-3 text-xs text-muted">
        <p className="font-medium text-ink">{title || "Options"} unavailable</p>
        <p className="mt-1">No matching options were returned. Try adjusting dates, budget, or destination.</p>
      </div>
    );
  }

  return (
    <div className="mt-2 space-y-2">
      <div className="flex flex-wrap items-center justify-between gap-2">
        {title && <p className="text-xs font-semibold text-ink">{title}</p>}
        {onRefresh && (
          <button
            type="button"
            onClick={onRefresh}
            className="rounded-input border border-border bg-surface px-2.5 py-1 text-[11px] font-medium text-ink hover:bg-subtle"
          >
            Refresh
          </button>
        )}
      </div>
      {providerErrors.length > 0 && (
        <div className="rounded-input border border-warn bg-warn-soft px-2.5 py-1.5 text-[11px] text-warn">
          {providerErrors.map((e) => `${e.provider}: ${e.message}`).join(" · ")}
        </div>
      )}
      <div className="grid grid-cols-1 gap-gap sm:grid-cols-[150px_minmax(0,1fr)]">
        <aside className="space-y-2 rounded-card border border-hairline bg-surface p-2.5 text-xs" aria-label="Filter options">
          <div>
            <label htmlFor="opt-sort" className="block font-medium text-ink">
              Sort by
            </label>
            <select
              id="opt-sort"
              value={sortBy}
              onChange={(e) => setSortBy(e.target.value as "price" | "duration")}
              className="mt-1 w-full rounded-input border border-border bg-panel px-2 py-1 text-ink"
            >
              <option value="price">Lowest price</option>
              <option value="duration">Shortest duration</option>
            </select>
          </div>
          <div>
            <label htmlFor="opt-stops" className="block font-medium text-ink">
              Max stops
            </label>
            <select
              id="opt-stops"
              value={maxStops}
              onChange={(e) => setMaxStops(e.target.value as "all" | "0" | "1")}
              className="mt-1 w-full rounded-input border border-border bg-panel px-2 py-1 text-ink"
            >
              <option value="all">Any</option>
              <option value="0">Non-stop</option>
              <option value="1">Up to 1 stop</option>
            </select>
          </div>
          <div>
            <label htmlFor="opt-price" className="block font-medium text-ink">
              Max price
            </label>
            <input
              id="opt-price"
              type="number"
              min={0}
              placeholder="No limit"
              value={maxPrice}
              onChange={(e) => setMaxPrice(e.target.value)}
              className="mt-1 w-full rounded-input border border-border bg-panel px-2 py-1 text-ink"
            />
          </div>
        </aside>

        <div className="min-w-0 space-y-2">
          {filtered.length === 0 ? (
            <div className="rounded-card border border-hairline bg-subtle p-3 text-xs text-muted">
              No options match the current filters.
            </div>
          ) : (
            filtered.map((item) => (
              <OptionCard
                key={item.id}
                {...item}
                selected={focusedId === item.id}
                onFocus={
                  onFocusItem
                    ? () => onFocusItem({ type: "option", id: item.id, title: item.title })
                    : undefined
                }
                onSave={onSaveOption ? () => onSaveOption(item) : undefined}
                onRecordBooking={onRecordBooking}
              />
            ))
          )}
        </div>
      </div>
    </div>
  );
}
