import { useCallback, useEffect, useReducer, useRef } from "react";
import { API_BASE, type MessageRecord, type PendingActionRecord } from "../lib/api";
import type { OptionCardProps } from "../components/OptionCard";
import type { TripContext } from "../lib/formatTripContext";

export type UiBlock =
  | {
      type: "options";
      title?: string;
      items: OptionCardProps[];
      provider_errors?: Array<{ provider: string; message: string }>;
      stale?: boolean;
    }
  | { type: "itinerary_day"; title?: string; items: Array<Record<string, unknown>> }
  | { type: "summary"; title?: string; summary: Record<string, unknown> };

export interface ToolActivity {
  name: string;
  label: string;
  status: "running" | "done";
  summary?: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  tools: ToolActivity[];
  uiBlocks: UiBlock[];
  proposals: PendingActionRecord[];
  suggestions: string[];
}

export interface FocusTarget {
  type: "place" | "stop" | "option";
  id: string;
  title?: string;
  lat?: number | null;
  lng?: number | null;
}

export interface ChatState {
  messages: ChatMessage[];
  streaming: boolean;
  error: string | null;
  lastUserText: string | null;
  conversationId: string | null;
  tripId: string | null;
  tripContext: TripContext | null;
  missingRequired: string[];
  contextTitle: string | null;
  tripUpdateCount: number;
}

export type SseEvent =
  | { type: "text_delta"; data: { text: string; suggestions?: string[] } }
  | { type: "tool_start"; data: { name: string; label?: string } }
  | { type: "tool_result"; data: { name: string; summary: string } }
  | { type: "ui_blocks"; data: { blocks: UiBlock[] } }
  | { type: "proposal"; data: { pending_action: PendingActionRecord } }
  | { type: "trip_update"; data: { trip_id: string } }
  | {
      type: "context_update";
      data: {
        trip_id: string | null;
        context: TripContext;
        title?: string;
        missing_required?: string[];
      };
    }
  | { type: "error"; data: { message: string } }
  | { type: "done"; data: { conversation_id?: string; trip_id?: string | null } };

export type ChatAction =
  | {
      type: "load_history";
      conversationId: string | null;
      records: MessageRecord[];
      tripId?: string | null;
      tripContext?: TripContext | null;
    }
  | { type: "start_send"; text: string }
  | { type: "sse"; event: SseEvent }
  | { type: "stream_error"; message: string }
  | { type: "update_proposal"; action: PendingActionRecord };

export const initialChatState: ChatState = {
  messages: [],
  streaming: false,
  error: null,
  lastUserText: null,
  conversationId: null,
  tripId: null,
  tripContext: null,
  missingRequired: [],
  contextTitle: null,
  tripUpdateCount: 0,
};

export function parseSseChunk(buffer: string): { events: SseEvent[]; rest: string } {
  const normalized = buffer.replace(/\r\n/g, "\n");
  const blocks = normalized.split("\n\n");
  const rest = blocks.pop() ?? "";
  const events: SseEvent[] = [];

  for (const block of blocks) {
    if (!block.trim()) continue;
    let eventType = "";
    const dataLines: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) {
        eventType = line.slice(6).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice(5).trim());
      }
    }
    if (!eventType || dataLines.length === 0) continue;
    try {
      const parsed = JSON.parse(dataLines.join("\n")) as Record<string, unknown>;
      events.push({ type: eventType, data: parsed } as SseEvent);
    } catch {
      // ignore malformed JSON chunk
    }
  }
  return { events, rest };
}

function updateLastAssistant(
  messages: ChatMessage[],
  updater: (msg: ChatMessage) => ChatMessage
): ChatMessage[] {
  if (messages.length === 0) return messages;
  const last = messages[messages.length - 1];
  if (last.role !== "assistant") return messages;
  return [...messages.slice(0, -1), updater(last)];
}

export function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "load_history":
      return {
        ...initialChatState,
        conversationId: action.conversationId,
        tripId: action.tripId ?? null,
        tripContext: action.tripContext ?? null,
        messages: action.records.map((r) => ({
          id: r.id,
          role: r.role,
          text: r.content,
          tools: (r.tool_calls || []).map((t) => ({
            name: t.name,
            label: t.name,
            status: "done",
            summary: t.summary,
          })),
          uiBlocks: [],
          proposals: [],
          suggestions: [],
        })),
      };
    case "start_send": {
      const ts = Date.now();
      return {
        ...state,
        streaming: true,
        error: null,
        lastUserText: action.text,
        messages: [
          ...state.messages,
          { id: `u-${ts}`, role: "user", text: action.text, tools: [], uiBlocks: [], proposals: [], suggestions: [] },
          { id: `a-${ts}`, role: "assistant", text: "", tools: [], uiBlocks: [], proposals: [], suggestions: [] },
        ],
      };
    }
    case "stream_error":
      return { ...state, streaming: false, error: action.message };
    case "update_proposal":
      return {
        ...state,
        messages: state.messages.map((m) => ({
          ...m,
          proposals: m.proposals.map((p) => (p.id === action.action.id ? action.action : p)),
        })),
      };
    case "sse": {
      const ev = action.event;
      if (ev.type === "tool_start") {
        return {
          ...state,
          messages: updateLastAssistant(state.messages, (m) => ({
            ...m,
            tools: [
              ...m.tools,
              { name: ev.data.name, label: ev.data.label || `Running ${ev.data.name}...`, status: "running" },
            ],
          })),
        };
      }
      if (ev.type === "tool_result") {
        return {
          ...state,
          messages: updateLastAssistant(state.messages, (m) => {
            const idx = m.tools.findIndex((t) => t.name === ev.data.name && t.status === "running");
            if (idx === -1) return m;
            const tools = [...m.tools];
            tools[idx] = { ...tools[idx], status: "done", summary: ev.data.summary };
            return { ...m, tools };
          }),
        };
      }
      if (ev.type === "ui_blocks") {
        return {
          ...state,
          messages: updateLastAssistant(state.messages, (m) => ({
            ...m,
            uiBlocks: [...m.uiBlocks, ...(ev.data.blocks || [])],
          })),
        };
      }
      if (ev.type === "proposal") {
        return {
          ...state,
          messages: updateLastAssistant(state.messages, (m) => ({
            ...m,
            proposals: [...m.proposals, ev.data.pending_action],
          })),
        };
      }
      if (ev.type === "text_delta") {
        return {
          ...state,
          messages: updateLastAssistant(state.messages, (m) => ({
            ...m,
            text: m.text + ev.data.text,
            suggestions: ev.data.suggestions?.length ? ev.data.suggestions : m.suggestions,
          })),
        };
      }
      if (ev.type === "trip_update") {
        return { ...state, tripUpdateCount: state.tripUpdateCount + 1 };
      }
      if (ev.type === "context_update") {
        return {
          ...state,
          tripId: ev.data.trip_id ?? state.tripId,
          tripContext: ev.data.context,
          missingRequired: ev.data.missing_required ?? state.missingRequired,
          contextTitle: ev.data.title ?? state.contextTitle,
          tripUpdateCount: state.tripUpdateCount + 1,
        };
      }
      if (ev.type === "error") {
        return { ...state, streaming: false, error: ev.data.message };
      }
      if (ev.type === "done") {
        return {
          ...state,
          streaming: false,
          conversationId: ev.data.conversation_id || state.conversationId,
          tripId: ev.data.trip_id ?? state.tripId,
        };
      }
      return state;
    }
  }
}

export function useChatStream(token: string | null, tripId: string | null) {
  const [state, dispatch] = useReducer(chatReducer, initialChatState);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => () => abortRef.current?.abort(), []);

  const sendMessage = useCallback(
    async (text: string, focus?: FocusTarget | null) => {
      const trimmed = text.trim();
      if (!trimmed || !token) return;
      abortRef.current?.abort();
      const controller = new AbortController();
      abortRef.current = controller;
      dispatch({ type: "start_send", text: trimmed });

      try {
        const res = await fetch(`${API_BASE}/api/chat`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify({
            conversation_id: state.conversationId,
            trip_id: tripId,
            message: trimmed,
            ...(focus ? { focus } : {}),
          }),
          signal: controller.signal,
        });
        if (!res.ok || !res.body) {
          throw new Error(`Chat failed (HTTP ${res.status})`);
        }
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const { events, rest } = parseSseChunk(buffer);
          buffer = rest;
          for (const event of events) {
            dispatch({ type: "sse", event });
          }
        }
        if (buffer.trim()) {
          const { events } = parseSseChunk(buffer + "\n\n");
          for (const event of events) {
            dispatch({ type: "sse", event });
          }
        }
        dispatch({ type: "sse", event: { type: "done", data: {} } });
      } catch (err: unknown) {
        if (err instanceof DOMException && err.name === "AbortError") return;
        dispatch({
          type: "stream_error",
          message: err instanceof Error ? err.message : "Connection failed",
        });
      }
    },
    [token, tripId, state.conversationId]
  );

  const loadHistory = useCallback(
    (
      conversationId: string | null,
      records: MessageRecord[],
      tripId: string | null = null,
      tripContext: TripContext | null = null
    ) => {
      abortRef.current?.abort();
      dispatch({ type: "load_history", conversationId, records, tripId, tripContext });
    },
    []
  );

  const updateProposal = useCallback((action: PendingActionRecord) => {
    dispatch({ type: "update_proposal", action });
  }, []);

  return { state, sendMessage, loadHistory, updateProposal };
}
