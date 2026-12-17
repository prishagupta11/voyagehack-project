export const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export interface TripRecord {
  id: string;
  user_id: string;
  title: string;
  destination: string;
  status: string;
  currency: string;
  budget_total?: string | null;
}

export interface TripItemRecord {
  id: string;
  trip_id: string;
  type: "flight" | "hotel" | "transfer" | "activity" | "place";
  day_index: number;
  order_index: number;
  start_time: string | null;
  end_time: string | null;
  place_id: string | null;
  lat: number | null;
  lng: number | null;
  cost: string | null;
  currency: string;
  source: "google" | "simulated";
  details: Record<string, unknown>;
  status: string;
}

export interface TripWithItemsRecord extends TripRecord {
  items: TripItemRecord[];
}

export interface ConversationRecord {
  id: string;
  user_id: string;
  trip_id: string | null;
  created_at: string;
}

export interface MessageRecord {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls?: Array<{ name: string; summary: string }> | null;
  created_at: string;
}

export interface PendingActionRecord {
  id: string;
  trip_id: string;
  kind: string;
  summary: string;
  payload: Record<string, unknown>;
  status: "pending" | "approved" | "rejected" | "expired" | "failed";
  expires_at: string;
  created_at: string;
}

async function apiJson<T>(path: string, token: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const body = (await res.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // ignore non-JSON error body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export function fetchTrips(token: string): Promise<TripRecord[]> {
  return apiJson<TripRecord[]>("/api/trips", token);
}

export function fetchTripDetail(token: string, tripId: string): Promise<TripWithItemsRecord> {
  return apiJson<TripWithItemsRecord>(`/api/trips/${tripId}`, token);
}

export function createTrip(
  token: string,
  payload: { title: string; destination: string; travellers?: number }
): Promise<TripRecord> {
  return apiJson<TripRecord>("/api/trips", token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchConversations(token: string): Promise<ConversationRecord[]> {
  return apiJson<ConversationRecord[]>("/api/chat/conversations", token);
}

export function fetchMessages(token: string, conversationId: string): Promise<MessageRecord[]> {
  return apiJson<MessageRecord[]>(`/api/chat/conversations/${conversationId}/messages`, token);
}

export function approveAction(
  token: string,
  actionId: string
): Promise<{ action: PendingActionRecord; idempotent: boolean }> {
  return apiJson(`/api/actions/${actionId}/approve`, token, { method: "POST" });
}

export function rejectAction(token: string, actionId: string): Promise<PendingActionRecord> {
  return apiJson(`/api/actions/${actionId}/reject`, token, { method: "POST" });
}
