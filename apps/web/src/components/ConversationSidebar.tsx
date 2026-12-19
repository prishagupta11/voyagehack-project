import type { ConversationRecord, TripRecord } from "../lib/api";

interface ConversationSidebarProps {
  trips: TripRecord[];
  conversations: ConversationRecord[];
  selectedTripId: string | null;
  selectedConvId: string | null;
  onSelectTrip: (tripId: string) => void;
  onSelectConversation: (convId: string) => void;
  onNewTrip: () => void;
  creatingTrip: boolean;
  online: boolean;
  open: boolean;
  onClose: () => void;
}

export function ConversationSidebar({
  trips,
  conversations,
  selectedTripId,
  selectedConvId,
  onSelectTrip,
  onSelectConversation,
  onNewTrip,
  creatingTrip,
  online,
  open,
  onClose,
}: ConversationSidebarProps) {
  const tripById = new Map(trips.map((t) => [t.id, t]));

  const content = (
    <div className="flex h-full min-w-0 flex-col bg-panel">
      <div className="flex items-center justify-between border-b border-hairline px-3 py-2.5">
        <span className="font-display text-xs font-semibold uppercase tracking-wide text-muted">
          Trips &amp; Chats
        </span>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => {
              onNewTrip();
              onClose();
            }}
            disabled={creatingTrip || !online}
            className="rounded-input bg-accent px-2.5 py-1 text-xs font-medium text-on-accent hover:opacity-90 disabled:opacity-50"
          >
            {creatingTrip ? "..." : "+ New"}
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close sidebar"
            className="rounded-input border border-border px-2 py-1 text-xs text-muted xl:hidden"
          >
            ✕
          </button>
        </div>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto p-2" aria-label="Trip conversations">
        {trips.length === 0 && conversations.length === 0 ? (
          <p className="p-2 text-xs text-muted">No trips yet. Start a conversation to create one.</p>
        ) : (
          trips.map((trip) => {
            const active = trip.id === selectedTripId;
            return (
              <button
                key={trip.id}
                type="button"
                onClick={() => {
                  onSelectTrip(trip.id);
                  onClose();
                }}
                aria-current={active ? "page" : undefined}
                className={`w-full rounded-input border px-3 py-2 text-left text-xs transition ${
                  active
                    ? "border-accent bg-accent-soft text-accent-ink"
                    : "border-transparent bg-surface text-ink hover:border-hairline hover:bg-subtle"
                }`}
              >
                <p className="truncate font-semibold">{trip.title || "New trip"}</p>
                <p className="mt-0.5 truncate text-[11px] text-muted">
                  {trip.destination !== "Undecided" ? trip.destination : "Destination not set"} ·{" "}
                  <span className="capitalize">{trip.status}</span>
                </p>
              </button>
            );
          })
        )}

        {conversations.some((c) => !c.trip_id || !tripById.has(c.trip_id)) && (
          <div className="mt-3 border-t border-hairline pt-2">
            <p className="px-2 pb-1 text-[11px] font-medium text-muted">Other chats</p>
            {conversations
              .filter((c) => !c.trip_id || !tripById.has(c.trip_id))
              .map((c) => {
                const active = c.id === selectedConvId;
                return (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => {
                      onSelectConversation(c.id);
                      onClose();
                    }}
                    className={`w-full rounded-input border px-3 py-1.5 text-left text-xs ${
                      active ? "border-accent bg-accent-soft text-accent-ink" : "border-transparent text-muted hover:bg-subtle"
                    }`}
                  >
                    Chat {c.id.slice(0, 8)}
                  </button>
                );
              })}
          </div>
        )}
      </nav>
    </div>
  );

  return (
    <>
      <aside className="hidden min-h-0 border-r border-hairline xl:block" aria-label="Sidebar">
        {content}
      </aside>
      {open && (
        <div className="fixed inset-0 z-40 flex xl:hidden" role="dialog" aria-modal="true" aria-label="Conversations drawer">
          <div className="w-72 max-w-[85vw] border-r border-hairline bg-panel shadow-lg">{content}</div>
          <button
            type="button"
            aria-label="Close drawer backdrop"
            onClick={onClose}
            className="flex-1 bg-ink/30"
          />
        </div>
      )}
    </>
  );
}
