import type { ConversationRecord, TripRecord } from "../lib/api";

interface TripSwitcherProps {
  trips: TripRecord[];
  selectedTripId: string | null;
  onSelectTrip: (tripId: string | null) => void;
  conversations: ConversationRecord[];
  selectedConvId: string | null;
  onSelectConversation: (convId: string | null) => void;
  onNewTrip: () => void;
  creatingTrip: boolean;
  online: boolean;
  sessionLabel: string;
}

export function TripSwitcher({
  trips,
  selectedTripId,
  onSelectTrip,
  conversations,
  selectedConvId,
  onSelectConversation,
  onNewTrip,
  creatingTrip,
  online,
  sessionLabel,
}: TripSwitcherProps) {
  return (
    <header className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-panel px-4 py-3">
      <div className="flex items-center gap-3">
        <h1 className="text-base font-semibold text-ink">AI Travel Copilot</h1>
        <span
          className={`rounded-full px-2 py-0.5 text-xs font-medium ${
            online ? "bg-emerald-50 text-ok" : "bg-red-50 text-err"
          }`}
        >
          {online ? sessionLabel : "Offline"}
        </span>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <label className="sr-only" htmlFor="trip-select">
          Select trip
        </label>
        <select
          id="trip-select"
          value={selectedTripId ?? ""}
          onChange={(e) => onSelectTrip(e.target.value || null)}
          className="rounded-md border border-border bg-surface px-2.5 py-1.5 text-ink"
        >
          <option value="">No active trip</option>
          {trips.map((t) => (
            <option key={t.id} value={t.id}>
              {t.title} ({t.destination})
            </option>
          ))}
        </select>

        <label className="sr-only" htmlFor="conv-select">
          Select conversation
        </label>
        <select
          id="conv-select"
          value={selectedConvId ?? ""}
          onChange={(e) => onSelectConversation(e.target.value || null)}
          className="rounded-md border border-border bg-surface px-2.5 py-1.5 text-ink"
        >
          <option value="">New conversation</option>
          {conversations.map((c) => (
            <option key={c.id} value={c.id}>
              Chat {c.id.slice(0, 8)}
            </option>
          ))}
        </select>

        <button
          type="button"
          onClick={onNewTrip}
          disabled={creatingTrip || !online}
          className="rounded-md bg-accent px-3 py-1.5 font-medium text-white hover:opacity-90 disabled:opacity-50"
        >
          {creatingTrip ? "Creating..." : "New trip"}
        </button>
      </div>
    </header>
  );
}
