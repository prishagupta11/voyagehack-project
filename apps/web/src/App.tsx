import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import { ConversationSidebar } from "./components/ConversationSidebar";
import { DashboardTabs } from "./components/DashboardTabs";
import { MessageList } from "./components/MessageList";
import { PreferencesBar } from "./components/PreferencesBar";
import { TripSwitcher } from "./components/TripSwitcher";
import { useChatStream, type FocusTarget } from "./hooks/useChatStream";
import {
  API_BASE,
  addExpense,
  addShortlist,
  createTrip,
  deleteShortlistItem,
  deleteTripItem,
  fetchConversations,
  fetchDashboard,
  fetchMessages,
  fetchPreferences,
  fetchTrips,
  fetchTripState,
  patchPreferences,
  patchTripItem,
  recordExternalBooking,
  refreshShortlistItem,
  renameTrip,
  replanTrip,
  searchAddPlace,
  type ConversationRecord,
  type DashboardResponse,
  type TripItemRecord,
  type TripRecord,
  type UserPreferences,
} from "./lib/api";
import { ensureAnonSession } from "./lib/supabase";

export function parseTripIdFromPath(pathname: string): string | null {
  const m = /^\/trips\/([^/]+)\/?$/.exec(pathname);
  return m ? decodeURIComponent(m[1]) : null;
}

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
  const [dashboard, setDashboard] = useState<DashboardResponse | null>(null);
  const [dashboardLoading, setDashboardLoading] = useState(false);
  const [dashboardError, setDashboardError] = useState<string | null>(null);
  const [activeDay, setActiveDay] = useState(0);
  const [selectedItemId, setSelectedItemId] = useState<string | null>(null);
  const [conversations, setConversations] = useState<ConversationRecord[]>([]);
  const [loadingInit, setLoadingInit] = useState(true);
  const [restoringTrip, setRestoringTrip] = useState(false);
  const [creatingTrip, setCreatingTrip] = useState(false);
  const [online, setOnline] = useState(() => (typeof navigator !== "undefined" ? navigator.onLine : true));
  const [mobileTab, setMobileTab] = useState<"chat" | "trip">("chat");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [preferences, setPreferences] = useState<UserPreferences>({});
  const [focusedTarget, setFocusedTarget] = useState<FocusTarget | null>(null);
  const [itineraryWarnings, setItineraryWarnings] = useState<string[]>([]);
  const [input, setInput] = useState("");
  const inputRef = useRef<HTMLInputElement | null>(null);
  const dashSeqRef = useRef(0);
  const restoreSeqRef = useRef(0);

  const { state, sendMessage, loadHistory, updateProposal } = useChatStream(token, selectedTripId);

  const refreshDashboard = useCallback(() => {
    const reqId = ++dashSeqRef.current;
    if (!token || !selectedTripId) {
      setDashboard(null);
      setDashboardLoading(false);
      setDashboardError(null);
      return;
    }
    setDashboardLoading(true);
    setDashboardError(null);
    fetchDashboard(token, selectedTripId)
      .then((data) => {
        if (dashSeqRef.current !== reqId) return;
        setDashboard(data);
        setActiveDay(0);
      })
      .catch((err: unknown) => {
        if (dashSeqRef.current !== reqId) return;
        setDashboardError(err instanceof Error ? err.message : "Failed to load dashboard");
      })
      .finally(() => {
        if (dashSeqRef.current === reqId) setDashboardLoading(false);
      });
  }, [token, selectedTripId]);

  useEffect(() => {
    refreshDashboard();
  }, [refreshDashboard, state.tripUpdateCount]);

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

  const restoreTrip = useCallback(
    async (accessToken: string, tripId: string, pushUrl = true) => {
      const reqId = ++restoreSeqRef.current;
      ++dashSeqRef.current;
      setSelectedTripId(tripId);
      loadHistory(null, [], tripId, null);
      setRestoringTrip(true);
      setDashboardLoading(true);
      setDashboardError(null);
      if (pushUrl && typeof window !== "undefined" && window.location.pathname !== `/trips/${tripId}`) {
        window.history.pushState({}, "", `/trips/${tripId}`);
      }
      try {
        const st = await fetchTripState(accessToken, tripId);
        if (restoreSeqRef.current !== reqId) return;
        setDashboard(st);
        setActiveDay(0);
        loadHistory(st.conversation_id, st.messages, tripId, st.context);
      } catch (err: unknown) {
        if (restoreSeqRef.current !== reqId) return;
        setDashboardError(err instanceof Error ? err.message : "Failed to load trip state");
      } finally {
        if (restoreSeqRef.current === reqId) {
          setRestoringTrip(false);
          setDashboardLoading(false);
        }
      }
    },
    [loadHistory]
  );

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
        const [tripList, convList, prefData] = await Promise.all([
          fetchTrips(session.access_token).catch(() => []),
          fetchConversations(session.access_token).catch(() => []),
          fetchPreferences(session.access_token).catch(() => ({})),
        ]);
        if (!active) return;
        setTrips(tripList);
        setConversations(convList);
        setPreferences(prefData);
        const urlTripId =
          typeof window !== "undefined" ? parseTripIdFromPath(window.location.pathname) : null;
        const targetId =
          (urlTripId && tripList.some((t) => t.id === urlTripId) ? urlTripId : null) ||
          urlTripId ||
          tripList[0]?.id ||
          null;
        if (targetId) {
          await restoreTrip(session.access_token, targetId, false);
        }
        if (active) setLoadingInit(false);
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
  }, [restoreTrip]);

  useEffect(() => {
    if (!token) return;
    const onPop = () => {
      const tid = parseTripIdFromPath(window.location.pathname);
      if (tid) void restoreTrip(token, tid, false);
    };
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, [token, restoreTrip]);

  useEffect(() => {
    if (!token || !state.tripId) return;
    if (state.tripId !== selectedTripId) {
      setSelectedTripId(state.tripId);
      if (typeof window !== "undefined" && window.location.pathname !== `/trips/${state.tripId}`) {
        window.history.pushState({}, "", `/trips/${state.tripId}`);
      }
      fetchTrips(token).then(setTrips).catch(() => {});
      fetchConversations(token).then(setConversations).catch(() => {});
    }
    if (state.contextTitle) {
      setTrips((prev) =>
        prev.map((t) =>
          t.id === state.tripId && !t.title_custom ? { ...t, title: state.contextTitle! } : t
        )
      );
    }
  }, [token, state.tripId, state.contextTitle, state.conversationId, selectedTripId]);

  async function handleSelectTrip(tripId: string | null) {
    if (!tripId || !token) {
      ++restoreSeqRef.current;
      ++dashSeqRef.current;
      setRestoringTrip(false);
      setSelectedTripId(null);
      setDashboard(null);
      setDashboardLoading(false);
      setDashboardError(null);
      loadHistory(null, []);
      if (typeof window !== "undefined" && window.location.pathname !== "/") {
        window.history.pushState({}, "", "/");
      }
      return;
    }
    await restoreTrip(token, tripId, true);
  }

  async function handleSelectConversation(convId: string | null) {
    if (!convId || !token) {
      ++restoreSeqRef.current;
      setRestoringTrip(false);
      loadHistory(null, [], selectedTripId);
      return;
    }
    const conv = conversations.find((c) => c.id === convId);
    if (conv?.trip_id) {
      await restoreTrip(token, conv.trip_id, true);
      return;
    }
    const reqId = ++restoreSeqRef.current;
    setRestoringTrip(false);
    const msgs = await fetchMessages(token, convId).catch(() => []);
    if (restoreSeqRef.current !== reqId) return;
    loadHistory(convId, msgs);
  }

  async function handleRenameTrip(title: string) {
    if (!token || !selectedTripId) return;
    const updated = await renameTrip(token, selectedTripId, title);
    setTrips((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
    setDashboard((prev) => (prev ? { ...prev, trip: { ...prev.trip, title: updated.title } } : prev));
  }

  async function handleNewTrip() {
    if (!token || creatingTrip) return;
    ++restoreSeqRef.current;
    ++dashSeqRef.current;
    setRestoringTrip(false);
    setCreatingTrip(true);
    try {
      const trip = await createTrip(token, {
        title: "New trip",
        destination: "Undecided",
        travellers: 1,
      });
      setTrips((prev) => [trip, ...prev]);
      setSelectedTripId(trip.id);
      loadHistory(null, [], trip.id, {});
      if (typeof window !== "undefined") {
        window.history.pushState({}, "", `/trips/${trip.id}`);
      }
      inputRef.current?.focus();
    } finally {
      setCreatingTrip(false);
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    if (!input.trim() || state.streaming || restoringTrip || !online || !token) return;
    const text = input;
    const focusToSend = focusedTarget;
    setInput("");
    setFocusedTarget(null);
    void sendMessage(text, focusToSend);
    inputRef.current?.focus();
  }

  async function handleUpdatePreferences(patch: UserPreferences) {
    if (!token) return;
    const updated = await patchPreferences(token, patch).catch(() => null);
    if (updated) setPreferences(updated);
  }

  const activeTrip = trips.find((t) => t.id === selectedTripId) || null;

  return (
    <div className="flex h-screen flex-col overflow-x-hidden bg-surface text-ink">
      <TripSwitcher
        trips={trips}
        selectedTripId={selectedTripId}
        onSelectTrip={(id) => void handleSelectTrip(id)}
        conversations={conversations}
        selectedConvId={state.conversationId}
        onSelectConversation={(id) => void handleSelectConversation(id)}
        onNewTrip={() => void handleNewTrip()}
        onRenameTrip={(title) => void handleRenameTrip(title)}
        onToggleSidebar={() => setSidebarOpen((v) => !v)}
        creatingTrip={creatingTrip}
        online={online}
        sessionLabel={sessionLabel}
      />
      <PreferencesBar preferences={preferences} onUpdate={(p) => void handleUpdatePreferences(p)} />

      <div className="flex border-b border-hairline bg-panel md:hidden" role="tablist">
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

      <main className="grid min-h-0 flex-1 grid-cols-1 md:grid-cols-[minmax(0,1fr)_minmax(340px,0.9fr)] xl:grid-cols-[272px_minmax(0,1fr)_minmax(360px,0.95fr)]">
        <ConversationSidebar
          trips={trips}
          conversations={conversations}
          selectedTripId={selectedTripId}
          selectedConvId={state.conversationId}
          onSelectTrip={(id) => void handleSelectTrip(id)}
          onSelectConversation={(id) => void handleSelectConversation(id)}
          onNewTrip={() => void handleNewTrip()}
          creatingTrip={creatingTrip}
          online={online}
          open={sidebarOpen}
          onClose={() => setSidebarOpen(false)}
        />

        <section
          className={`min-h-0 min-w-0 flex-col border-r border-hairline bg-surface ${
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
              missingRequired={state.missingRequired}
              focusedId={focusedTarget?.id}
              onFocusItem={setFocusedTarget}
              onSaveOption={(opt) => {
                if (!token || !selectedTripId) return;
                void addShortlist(token, selectedTripId, opt.kind, {
                  ...opt,
                  fetched_at: new Date().toISOString(),
                }).then(() => refreshDashboard());
              }}
              onRecordBooking={(draft) => {
                if (!token || !selectedTripId) return;
                void recordExternalBooking(token, selectedTripId, draft).then(() => refreshDashboard());
              }}
              onQuickReply={(text) => void sendMessage(text, focusedTarget)}
              onProposalUpdated={(action) => {
                updateProposal(action);
                refreshDashboard();
              }}
            />
          )}

          {state.error && (
            <div
              role="alert"
              className="mx-4 mb-2 flex items-center justify-between gap-2 rounded-card border border-err bg-err-soft px-3 py-2 text-xs text-err"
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
              disabled={!online || state.streaming || restoringTrip}
              className="min-w-0 flex-1 rounded-lg border border-border bg-surface px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-accent focus:outline-none disabled:opacity-60"
            />
            <button
              type="submit"
              disabled={!online || state.streaming || restoringTrip || !input.trim() || !token}
              className="rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {state.streaming ? "Sending..." : "Send"}
            </button>
          </form>
        </section>

        <aside
          className={`min-h-0 min-w-0 flex-col space-y-4 overflow-y-auto bg-panel p-card ${
            mobileTab === "trip" ? "flex" : "hidden md:flex"
          }`}
          aria-label="Trip summary"
        >
          <h2 className="font-display text-sm font-semibold text-ink">Trip Dashboard</h2>
          {dashboardError ? (
            <div className="rounded-card border border-err bg-err-soft p-3 text-xs text-err">
              <p>{dashboardError}</p>
              <button
                type="button"
                onClick={refreshDashboard}
                className="mt-2 font-semibold underline"
              >
                Retry
              </button>
            </div>
          ) : dashboard && dashboard.trip.id === selectedTripId ? (
            <DashboardTabs
              dashboard={dashboard}
              liveContext={state.tripContext}
              token={token}
              activeDay={activeDay}
              onSelectDay={setActiveDay}
              selectedItemId={selectedItemId}
              itineraryWarnings={itineraryWarnings}
              onMoveItem={(itemId, dayIndex, orderIndex) => {
                if (!token || !selectedTripId) return;
                void patchTripItem(token, selectedTripId, itemId, { day_index: dayIndex, order_index: orderIndex }).then(
                  (r) => {
                    setItineraryWarnings(r.warnings);
                    refreshDashboard();
                  }
                );
              }}
              onRemoveItem={(itemId) => {
                if (!token || !selectedTripId) return;
                void deleteTripItem(token, selectedTripId, itemId).then((r) => {
                  setItineraryWarnings(r.warnings);
                  refreshDashboard();
                });
              }}
              onUpdateTimes={(itemId, start_time, end_time) => {
                if (!token || !selectedTripId) return;
                void patchTripItem(token, selectedTripId, itemId, { start_time, end_time }).then((r) => {
                  setItineraryWarnings(r.warnings);
                  refreshDashboard();
                });
              }}
              onSearchAddPlace={(query, dayIndex) => {
                if (!token || !selectedTripId) return;
                void searchAddPlace(token, selectedTripId, query, dayIndex).then((r) => {
                  setItineraryWarnings(r.warnings);
                  refreshDashboard();
                });
              }}
              onRefreshShortlist={(id) => {
                if (!token || !selectedTripId) return;
                void refreshShortlistItem(token, selectedTripId, id).then(() => refreshDashboard());
              }}
              onRemoveShortlist={(id) => {
                if (!token || !selectedTripId) return;
                void deleteShortlistItem(token, selectedTripId, id).then(() => refreshDashboard());
              }}
              onReplan={() => {
                if (!token || !selectedTripId) return;
                void replanTrip(token, selectedTripId).then(() => void sendMessage("Please review the re-plan proposal."));
              }}
              onAddExpense={(payload) => {
                if (!token || !selectedTripId) return;
                void addExpense(token, selectedTripId, payload).then(() => refreshDashboard());
              }}
              onSelectItem={(item: TripItemRecord | null) => {
                setSelectedItemId(item?.id ?? null);
                setFocusedTarget(
                  item
                    ? {
                        type: item.type === "place" ? "place" : "stop",
                        id: item.id,
                        title: String(item.details?.title || item.type),
                        lat: item.lat,
                        lng: item.lng,
                      }
                    : null
                );
              }}
              onPromptAssistant={(prompt) => void sendMessage(prompt, focusedTarget)}
            />
          ) : activeTrip && dashboardLoading ? (
            <p className="text-xs text-muted">Loading trip dashboard...</p>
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
