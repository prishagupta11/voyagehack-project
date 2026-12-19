import { useState, type FormEvent } from "react";
import type { ConversationRecord, TripRecord } from "../lib/api";

interface TripSwitcherProps {
  trips: TripRecord[];
  selectedTripId: string | null;
  onSelectTrip: (tripId: string | null) => void;
  conversations: ConversationRecord[];
  selectedConvId: string | null;
  onSelectConversation: (convId: string | null) => void;
  onNewTrip: () => void;
  onRenameTrip: (title: string) => void;
  onToggleSidebar?: () => void;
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
  onRenameTrip,
  onToggleSidebar,
  creatingTrip,
  online,
  sessionLabel,
}: TripSwitcherProps) {
  const [editing, setEditing] = useState(false);
  const [draftTitle, setDraftTitle] = useState("");
  const activeTrip = trips.find((t) => t.id === selectedTripId);

  function startRename() {
    if (!activeTrip) return;
    setDraftTitle(activeTrip.title);
    setEditing(true);
  }

  function submitRename(e: FormEvent) {
    e.preventDefault();
    const trimmed = draftTitle.trim();
    if (trimmed) onRenameTrip(trimmed);
    setEditing(false);
  }

  return (
    <header className="flex flex-wrap items-center justify-between gap-2 border-b border-hairline bg-panel px-4 py-3">
      <div className="flex items-center gap-2.5">
        {onToggleSidebar && (
          <button
            type="button"
            onClick={onToggleSidebar}
            aria-label="Open conversations"
            className="rounded-input border border-border bg-surface px-2.5 py-1 text-xs font-medium text-ink xl:hidden"
          >
            ☰ Chats
          </button>
        )}
        <h1 className="font-display text-base font-semibold text-ink">AI Travel Copilot</h1>
        <span
          className={`rounded-pill px-2 py-0.5 text-xs font-medium ${
            online ? "bg-ok-soft text-ok" : "bg-err-soft text-err"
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

        {activeTrip && !editing && (
          <button
            type="button"
            onClick={startRename}
            className="rounded-md border border-border bg-surface px-2.5 py-1.5 text-ink hover:bg-panel"
          >
            Rename
          </button>
        )}
        {editing && (
          <form onSubmit={submitRename} className="flex items-center gap-1">
            <input
              aria-label="Trip title"
              value={draftTitle}
              onChange={(e) => setDraftTitle(e.target.value)}
              className="w-36 rounded-md border border-border bg-surface px-2 py-1 text-ink"
              autoFocus
            />
            <button type="submit" className="rounded-md bg-accent px-2 py-1 text-white">
              Save
            </button>
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="rounded-md border border-border px-2 py-1 text-muted"
            >
              Cancel
            </button>
          </form>
        )}
      </div>
    </header>
  );
}
