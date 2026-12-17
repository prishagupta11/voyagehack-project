import { useEffect, useRef, useState, type FormEvent } from "react";
import { ItineraryPanel } from "./components/ItineraryPanel";
import { MessageList } from "./components/MessageList";
import { TripMap } from "./components/TripMap";
import { TripSwitcher } from "./components/TripSwitcher";
import { useChatStream } from "./hooks/useChatStream";
import {
  API_BASE,
  createTrip,
  fetchConversations,
  fetchMessages,
  fetchTripDetail,
  fetchTrips,
  type ConversationRecord,
  type TripItemRecord,
  type TripRecord,
} from "./lib/api";
import { ensureAnonSession } from "./lib/supabase";

export interface HealthResponse {
  status: string;
  version: string;
}

const HEALTH_TIMEOUT_MS = 5000;

async function fetchOnce(baseUrl: string): Promise<HealthResponse> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(new Error("Request timed out")), HEALTH_TIMEOUT_MS);
  try {
    const res = await fetch(`${baseUrl}/health`, { signal: controller.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()) as HealthResponse;
  } finally {
    clearTimeout(timer);
  }
}

export async function fetchHealth(baseUrl = API_BASE): Promise<HealthResponse> {
  try {
    return await fetchOnce(baseUrl);
  } catch {
    return await fetchOnce(baseUrl);
  }
}

export function App() {
  const [token, setToken] = useState<string | null>(null);
  const [sessionLabel, setSessionLabel] = useState("Connecting...");
  const [trips, setTrips] = useState<TripRecord[]>([]);
  const [selectedTripId, setSelectedTripId] = useState<string | null>(null);
  const [tripItems, setTripItems] = useState<TripItemRecord[]>([]);
  const [activeDay, setActiveDay] = useState(0);
  const [selectedItemId, setSelectedItemId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<ConversationRecord[]>([]);
  const [loadingInit, setLoadingInit] = useState(true);
  const [creatingTrip, setCreatingTrip] = useState(false);
  const [online, setOnline] = useState(() => (typeof navigator !== "undefined" ? navigator.onLine : true));
  const [mobileTab, setMobileTab] = useState<"chat" | "trip">("chat");
  const [input, setInput] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);

  const { state, sendMessage, loadHistory, updateProposal } = useChatStream(token, selectedTripId);

  useEffect(() => {
    if (!token || !selectedTripId) {
      setTripItems([]);
      return;
    }
    let active = true;
    fetchTripDetail(token, selectedTripId)
      .then((detail) => {
        if (!active) return;
        setTripItems(detail.items);
        setActiveDay(0);
      })
      .catch(() => {
        if (active) setTripItems([]);
      });
    return () => {
      active = false;
    };
  }, [token, selectedTripId, state.tripUpdateCount]);

  useEffect(() => {
    const onOnline = () => setOnline(true);
    const onOffline = () => setOnline(false);
    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
    };
  }, []);

  useEffect(() => {
    let active = true;
    ensureAnonSession()
      .then(async (session) => {
        if (!active) return;
        if (!session) {
          setSessionLabel("Guest (offline auth)");
          setLoadingInit(false);
          return;
        }
        setToken(session.access_token);
        setSessionLabel(`Signed in (${session.user.id.slice(0, 6)})`);
        const [tripList, convList] = await Promise.all([
          fetchTrips(session.access_token).catch(() => []),
          fetchConversations(session.access_token).catch(() => []),
        ]);
        if (!active) return;
        setTrips(tripList);
        if (tripList.length > 0) setSelectedTripId(tripList[0].id);
        setConversations(convList);
        setLoadingInit(false);
      })
      .catch(() => {
        if (active) {
          setSessionLabel("Auth unavailable");
          setLoadingInit(false);
        }
      });
    return () => {
      active = false;
    };
  }, []);

  async function handleSelectConversation(convId: string | null) {
    if (!convId || !token) {
      loadHistory(null, []);
      return;
    }
    const msgs = await fetchMessages(token, convId).catch(() => []);
    loadHistory(convId, msgs);
  }

  async function handleNewTrip() {
    if (!token || creatingTrip) return;
    setCreatingTrip(true);
    try {
      const trip = await createTrip(token, {
        title: `Trip ${trips.length + 1}`,
        destination: "Undecided",
        travellers: 1,
      });
      setTrips((prev) => [trip, ...prev]);
      setSelectedTripId(trip.id);
      loadHistory(null, []);
      inputRef.current?.focus();
    } finally {
      setCreatingTrip(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!input.trim() || state.streaming || !online || !token) return;
    const text = input;
    setInput("");
    void sendMessage(text);
    inputRef.current?.focus();
  }

  const activeTrip = trips.find((t) => t.id === selectedTripId) || null;

  return (
    <div className="flex h-screen flex-col bg-surface text-ink">
      <TripSwitcher
        trips={trips}
        selectedTripId={selectedTripId}
        onSelectTrip={setSelectedTripId}
        conversations={conversations}
        selectedConvId={state.conversationId}
        onSelectConversation={(id) => void handleSelectConversation(id)}
        onNewTrip={() => void handleNewTrip()}
        creatingTrip={creatingTrip}
        online={online}
        sessionLabel={sessionLabel}
      />

      <div className="flex border-b border-border bg-panel md:hidden" role="tablist">
        <button
          type="button"
          role="tab"
          aria-selected={mobileTab === "chat"}
          onClick={() => setMobileTab("chat")}
          className={`flex-1 py-2 text-xs font-medium ${
            mobileTab === "chat" ? "border-b-2 border-accent text-accent" : "text-muted"
          }`}
        >
          Chat
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mobileTab === "trip"}
          onClick={() => setMobileTab("trip")}
          className={`flex-1 py-2 text-xs font-medium ${
            mobileTab === "trip" ? "border-b-2 border-accent text-accent" : "text-muted"
          }`}
        >
          Trip
        </button>
      </div>

      <main className="grid min-h-0 flex-1 grid-cols-1 md:grid-cols-[1.2fr_1fr]">
        <section
          className={`min-h-0 flex-col border-r border-border bg-surface ${
            mobileTab === "chat" ? "flex" : "hidden md:flex"
          }`}
          aria-label="Travel assistant chat"
        >
          {loadingInit ? (
            <div className="flex flex-1 items-center justify-center text-sm text-muted">
              Loading workspace...
            </div>
          ) : (
            <MessageList
              messages={state.messages}
              streaming={state.streaming}
              token={token}
              onQuickReply={(text) => void sendMessage(text)}
              onProposalUpdated={updateProposal}
            />
          )}

          {state.error && (
            <div
              role="alert"
              className="mx-4 mb-2 flex items-center justify-between gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-xs text-err"
            >
              <span>{state.error}</span>
              {state.lastUserText && (
                <button
                  type="button"
                  onClick={() => void sendMessage(state.lastUserText!)}
                  className="font-semibold underline"
                >
                  Retry
                </button>
              )}
            </div>
          )}

          <form
            onSubmit={handleSubmit}
            className="flex items-center gap-2 border-t border-border bg-panel p-3"
          >
            <label htmlFor="chat-input" className="sr-only">
              Message travel assistant
            </label>
            <input
              ref={inputRef}
              id="chat-input"
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder={online ? "Ask about destinations, flights, hotels..." : "You are offline"}
              disabled={!online || state.streaming}
              className="min-w-0 flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-accent focus:outline-none disabled:opacity-60"
            />
            <button
              type="submit"
              disabled={!online || state.streaming || !input.trim() || !token}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {state.streaming ? "Sending..." : "Send"}
            </button>
          </form>
        </section>

        <aside
          className={`min-h-0 flex-col space-y-4 overflow-y-auto bg-panel p-card ${
            mobileTab === "trip" ? "flex" : "hidden md:flex"
          }`}
          aria-label="Trip summary"
        >
          <h2 className="text-sm font-semibold text-ink">Trip Overview</h2>
          {activeTrip ? (
            <div className="space-y-4">
              <div className="space-y-1 rounded-lg border border-border bg-surface p-3 text-sm">
                <p className="font-semibold text-ink">{activeTrip.title}</p>
                <p className="text-xs text-muted">
                  Destination: {activeTrip.destination} · Status: {activeTrip.status}
                </p>
              </div>
              <TripMap
                items={tripItems.filter((i) => i.day_index === activeDay)}
                selectedItemId={selectedItemId}
                onSelectItem={(item) => setSelectedItemId(item.id)}
              />
              <ItineraryPanel
                items={tripItems}
                activeDay={activeDay}
                onSelectDay={(day) => {
                  setActiveDay(day);
                  setSelectedItemId(null);
                }}
                selectedItemId={selectedItemId}
                onSelectItem={(item) => setSelectedItemId(item.id)}
              />
            </div>
          ) : (
            <p className="text-sm text-muted">
              Select a trip or click &ldquo;New trip&rdquo; to start organizing your itinerary.
            </p>
          )}
        </aside>
      </main>
    </div>
  );
}
