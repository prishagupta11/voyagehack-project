import type { TripItemRecord } from "../lib/api";
import { formatInr } from "../lib/formatTripContext";

interface ItineraryPanelProps {
  items: TripItemRecord[];
  activeDay: number;
  onSelectDay: (day: number) => void;
  selectedItemId: string | null;
  onSelectItem: (item: TripItemRecord) => void;
}

export function groupItemsByDay(items: TripItemRecord[]): Map<number, TripItemRecord[]> {
  const map = new Map<number, TripItemRecord[]>();
  for (const item of items) {
    const list = map.get(item.day_index) ?? [];
    list.push(item);
    map.set(item.day_index, list);
  }
  for (const list of map.values()) {
    list.sort((a, b) => a.order_index - b.order_index);
  }
  return map;
}

export function computeItemsTotal(items: TripItemRecord[]): number {
  return items.reduce((sum, item) => sum + (item.cost ? Number(item.cost) : 0), 0);
}

function formatTimeRange(start: string | null, end: string | null): string {
  if (!start) return "Flexible time";
  const s = new Date(start).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  if (!end) return s;
  const e = new Date(end).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  return `${s} – ${e}`;
}

export function ItineraryPanel({
  items,
  activeDay,
  onSelectDay,
  selectedItemId,
  onSelectItem,
}: ItineraryPanelProps) {
  const grouped = groupItemsByDay(items);
  const days = Array.from(grouped.keys()).sort((a, b) => a - b);
  const dayItems = grouped.get(activeDay) ?? [];
  const totalCost = computeItemsTotal(items);
  const currency = items[0]?.currency || "INR";

  if (items.length === 0) {
    return (
      <div className="rounded-lg border border-border bg-surface p-4 text-xs text-muted">
        No itinerary items yet. Ask the assistant to build an itinerary for your trip.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Itinerary days">
          {days.map((day) => (
            <button
              key={day}
              type="button"
              role="tab"
              aria-selected={activeDay === day}
              onClick={() => onSelectDay(day)}
              className={`rounded-md px-2.5 py-1 text-xs font-medium ${
                activeDay === day
                  ? "bg-accent text-on-accent"
                  : "border border-border bg-surface text-ink hover:bg-subtle"
              }`}
            >
              Day {day + 1}
            </button>
          ))}
        </div>
        <span className="text-xs font-semibold text-ink">
          Total: {formatInr(totalCost, currency)}
        </span>
      </div>

      <ol className="space-y-2">
        {dayItems.map((item, idx) => {
          const title = String(item.details?.title || item.type);
          const travelMin = Number(item.details?.travel_minutes_from_prev || 0);
          const rating = item.details?.rating != null ? Number(item.details.rating) : null;
          const isSelected = selectedItemId === item.id;
          return (
            <li key={item.id}>
              {idx > 0 && travelMin > 0 && (
                <div className="mb-1 ml-3 border-l-2 border-dashed border-border pl-3 text-[11px] text-muted">
                  ↓ {travelMin} min travel
                </div>
              )}
              <button
                type="button"
                onClick={() => onSelectItem(item)}
                className={`w-full rounded-card border p-3 text-left text-xs transition ${
                  isSelected
                    ? "border-accent bg-accent-soft"
                    : "border-border bg-surface hover:bg-subtle"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold text-ink">
                    {idx + 1}. {title}
                  </span>
                  <div className="flex shrink-0 items-center gap-1.5">
                    {rating != null && !Number.isNaN(rating) && (
                      <span className="text-[11px] text-muted">★ {rating.toFixed(1)}</span>
                    )}
                    {item.source === "simulated" && (
                      <span className="rounded bg-warn-soft px-1.5 py-0.5 text-[10px] font-medium text-warn">
                        Simulated
                      </span>
                    )}
                    {item.cost && (
                      <span className="font-medium text-ink">
                        {formatInr(item.cost, item.currency)}
                      </span>
                    )}
                  </div>
                </div>
                <p className="mt-1 text-muted">{formatTimeRange(item.start_time, item.end_time)}</p>
              </button>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
