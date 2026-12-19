import { useState, type FormEvent } from "react";
import type { TripItemRecord } from "../lib/api";
import { formatInr } from "../lib/formatTripContext";

interface ItineraryPanelProps {
  items: TripItemRecord[];
  activeDay: number;
  onSelectDay: (day: number) => void;
  selectedItemId: string | null;
  onSelectItem: (item: TripItemRecord) => void;
  warnings?: string[];
  onMoveItem?: (itemId: string, dayIndex: number, orderIndex: number) => void;
  onRemoveItem?: (itemId: string) => void;
  onUpdateTimes?: (itemId: string, startIso: string | null, endIso: string | null) => void;
  onSearchAddPlace?: (query: string, dayIndex: number) => void;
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
  warnings = [],
  onMoveItem,
  onRemoveItem,
  onUpdateTimes,
  onSearchAddPlace,
}: ItineraryPanelProps) {
  const [placeQuery, setPlaceQuery] = useState("");
  const [editingTimeId, setEditingTimeId] = useState<string | null>(null);
  const [startTimeVal, setStartTimeVal] = useState("09:00");
  const [endTimeVal, setEndTimeVal] = useState("11:00");

  const grouped = groupItemsByDay(items);
  const days = Array.from(new Set([...grouped.keys(), activeDay])).sort((a, b) => a - b);
  const dayItems = grouped.get(activeDay) ?? [];
  const totalCost = computeItemsTotal(items);
  const currency = items[0]?.currency || "INR";

  function handleAddPlace(e: FormEvent) {
    e.preventDefault();
    if (!placeQuery.trim() || !onSearchAddPlace) return;
    onSearchAddPlace(placeQuery.trim(), activeDay);
    setPlaceQuery("");
  }

  function saveTimeEdit(item: TripItemRecord) {
    if (!onUpdateTimes) return;
    const baseDate = item.start_time ? item.start_time.slice(0, 10) : "2026-12-20";
    onUpdateTimes(item.id, `${baseDate}T${startTimeVal}:00Z`, `${baseDate}T${endTimeVal}:00Z`);
    setEditingTimeId(null);
  }

  return (
    <div className="space-y-3">
      {warnings.length > 0 && (
        <div role="alert" className="rounded-card border border-warn bg-warn-soft p-2.5 text-xs text-warn">
          {warnings.map((w) => (
            <p key={w}>{w}</p>
          ))}
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap gap-1.5" role="tablist" aria-label="Itinerary days">
          {days.map((day) => (
            <button
              key={day}
              type="button"
              role="tab"
              aria-selected={activeDay === day}
              onClick={() => onSelectDay(day)}
              className={`rounded-input px-2.5 py-1 text-xs font-medium ${
                activeDay === day
                  ? "bg-accent text-on-accent"
                  : "border border-border bg-surface text-ink hover:bg-subtle"
              }`}
            >
              Day {day + 1}
            </button>
          ))}
        </div>
        <span className="text-xs font-semibold text-ink">Total: {formatInr(totalCost, currency)}</span>
      </div>

      {onSearchAddPlace && (
        <form onSubmit={handleAddPlace} className="flex gap-1.5">
          <input
            aria-label="Add place by name"
            placeholder={`Add place to Day ${activeDay + 1}...`}
            value={placeQuery}
            onChange={(e) => setPlaceQuery(e.target.value)}
            className="min-w-0 flex-1 rounded-input border border-border bg-panel px-2.5 py-1 text-xs text-ink"
          />
          <button type="submit" className="rounded-input bg-accent px-2.5 py-1 text-xs font-medium text-on-accent">
            Add
          </button>
        </form>
      )}

      {dayItems.length === 0 ? (
        <div className="rounded-card border border-hairline bg-surface p-4 text-xs text-muted">
          No stops on Day {activeDay + 1}. Add a place above or ask the assistant to build an itinerary.
        </div>
      ) : (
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
                <div
                  className={`rounded-card border p-3 text-xs transition ${
                    isSelected ? "border-accent bg-accent-soft" : "border-hairline bg-surface"
                  }`}
                >
                  <button type="button" onClick={() => onSelectItem(item)} className="w-full text-left">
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
                          <span className="font-medium text-ink">{formatInr(item.cost, item.currency)}</span>
                        )}
                      </div>
                    </div>
                    <p className="mt-1 text-muted">{formatTimeRange(item.start_time, item.end_time)}</p>
                  </button>

                  {(onMoveItem || onRemoveItem || onUpdateTimes) && (
                    <div className="mt-2 flex flex-wrap items-center gap-1.5 border-t border-hairline pt-2 text-[11px]">
                      {onMoveItem && (
                        <>
                          <button
                            type="button"
                            disabled={idx === 0}
                            aria-label={`Move ${title} up`}
                            onClick={() => onMoveItem(item.id, activeDay, idx - 1)}
                            className="rounded border border-border px-1.5 py-0.5 text-ink disabled:opacity-40"
                          >
                            ↑
                          </button>
                          <button
                            type="button"
                            disabled={idx === dayItems.length - 1}
                            aria-label={`Move ${title} down`}
                            onClick={() => onMoveItem(item.id, activeDay, idx + 1)}
                            className="rounded border border-border px-1.5 py-0.5 text-ink disabled:opacity-40"
                          >
                            ↓
                          </button>
                          <select
                            aria-label={`Move ${title} to day`}
                            value={activeDay}
                            onChange={(e) => onMoveItem(item.id, Number(e.target.value), 0)}
                            className="rounded border border-border bg-panel px-1.5 py-0.5 text-ink"
                          >
                            {[0, 1, 2, 3, 4].map((d) => (
                              <option key={d} value={d}>
                                Day {d + 1}
                              </option>
                            ))}
                          </select>
                        </>
                      )}
                      {onUpdateTimes && (
                        <button
                          type="button"
                          onClick={() => setEditingTimeId(editingTimeId === item.id ? null : item.id)}
                          className="rounded border border-border px-1.5 py-0.5 text-ink"
                        >
                          Edit time
                        </button>
                      )}
                      {onRemoveItem && (
                        <button
                          type="button"
                          aria-label={`Remove ${title}`}
                          onClick={() => onRemoveItem(item.id)}
                          className="ml-auto rounded border border-err px-1.5 py-0.5 text-err hover:bg-err-soft"
                        >
                          Remove
                        </button>
                      )}
                    </div>
                  )}

                  {editingTimeId === item.id && (
                    <div className="mt-2 flex flex-wrap items-center gap-1.5">
                      <input type="time" value={startTimeVal} onChange={(e) => setStartTimeVal(e.target.value)} className="rounded border border-border bg-panel px-1.5 py-0.5 text-ink" />
                      <span>–</span>
                      <input type="time" value={endTimeVal} onChange={(e) => setEndTimeVal(e.target.value)} className="rounded border border-border bg-panel px-1.5 py-0.5 text-ink" />
                      <button type="button" onClick={() => saveTimeEdit(item)} className="rounded bg-accent px-2 py-0.5 text-on-accent">
                        Save
                      </button>
                    </div>
                  )}
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
