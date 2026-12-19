import type { TripContext } from "./formatTripContext";

export const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

export interface TripRecord {
  id: string;
  user_id: string;
  title: string;
  destination: string;
  status: string;
  currency: string;
  budget_total?: string | null;
  context?: TripContext;
  title_custom?: boolean;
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

export interface BookingRecord {
  id: string;
  trip_id: string;
  item_id: string | null;
  provider: string;
  provider_ref: string;
  status: "confirmed" | "cancelled" | "modified";
  price: string;
  currency: string;
  voucher: Record<string, unknown>;
  policy: Record<string, unknown>;
  created_at: string;
}

export interface TripEventRecord {
  id: string;
  trip_id: string;
  kind: string;
  detail: Record<string, unknown>;
  created_at: string;
}

export interface BudgetSummary {
  budget_total: string | null;
  planned: string;
  booked: string;
  remaining: string | null;
  over_budget: boolean;
  by_category: Record<string, string>;
  currency: string;
}

export interface DashboardResponse {
  trip: TripRecord & { start_date?: string | null; end_date?: string | null };
  items: TripItemRecord[];
  bookings: BookingRecord[];
  budget: BudgetSummary;
  events: TripEventRecord[];
}

export interface TripStateResponse extends DashboardResponse {
  context: TripContext;
  missing_required: string[];
  conversation_id: string | null;
  messages: MessageRecord[];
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

export function fetchDashboard(token: string, tripId: string): Promise<DashboardResponse> {
  return apiJson<DashboardResponse>(`/api/trips/${tripId}/dashboard`, token);
}

export function fetchTripState(token: string, tripId: string): Promise<TripStateResponse> {
  return apiJson<TripStateResponse>(`/api/trips/${tripId}/state`, token);
}

export function renameTrip(token: string, tripId: string, title: string): Promise<TripRecord> {
  return apiJson<TripRecord>(`/api/trips/${tripId}`, token, {
    method: "PATCH",
    body: JSON.stringify({ title }),
  });
}

export async function openVoucher(token: string, bookingId: string): Promise<void> {
  const popup = window.open("", "_blank");
  if (popup) popup.opener = null;
  try {
    const res = await fetch(`${API_BASE}/api/bookings/${bookingId}/voucher`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (!res.ok) throw new Error(`Voucher failed (HTTP ${res.status})`);
    const htmlText = await res.text();
    const blob = new Blob([htmlText], { type: "text/html" });
    const url = URL.createObjectURL(blob);
    if (popup && !popup.closed) {
      popup.location.href = url;
    } else {
      window.open(url, "_blank", "noopener");
    }
    setTimeout(() => URL.revokeObjectURL(url), 30000);
  } catch (err) {
    if (popup && !popup.closed) popup.close();
    throw err;
  }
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

export interface UserPreferences {
  budget_level?: string | null;
  stay_type?: string | null;
  pace?: string | null;
}

export function fetchPreferences(token: string): Promise<UserPreferences> {
  return apiJson<UserPreferences>("/api/profile/preferences", token);
}

export function patchPreferences(token: string, patch: UserPreferences): Promise<UserPreferences> {
  return apiJson<UserPreferences>("/api/profile/preferences", token, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export function approveAction(
  token: string,
  actionId: string,
  options?: { selected_offer_id?: string; excluded_item_ids?: string[] }
): Promise<{ action: PendingActionRecord; idempotent: boolean }> {
  return apiJson(`/api/actions/${actionId}/approve`, token, {
    method: "POST",
    body: options ? JSON.stringify(options) : undefined,
  });
}

export function rejectAction(token: string, actionId: string): Promise<PendingActionRecord> {
  return apiJson(`/api/actions/${actionId}/reject`, token, { method: "POST" });
}
