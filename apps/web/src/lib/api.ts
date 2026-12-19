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
  status: "confirmed" | "cancelled" | "modified" | "confirmed_by_user";
  price: string;
  currency: string;
  voucher: Record<string, unknown>;
  policy: Record<string, unknown>;
  created_at: string;
}

export interface ShortlistRecord {
  id: string;
  trip_id: string;
  kind: string;
  snapshot: Record<string, unknown>;
  created_at: string;
}

export interface ExpenseRecord {
  id: string;
  trip_id: string;
  category: "transport" | "stay" | "food" | "activity" | "other";
  amount: string;
  currency: string;
  note: string;
  date: string | null;
  kind: "planned" | "spent";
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
  expenses?: ExpenseRecord[];
  shortlist?: ShortlistRecord[];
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

export function patchTripItem(
  token: string,
  tripId: string,
  itemId: string,
  patch: { day_index?: number; order_index?: number; start_time?: string | null; end_time?: string | null }
): Promise<{ items: TripItemRecord[]; warnings: string[] }> {
  return apiJson(`/api/trips/${tripId}/items/${itemId}`, token, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export function deleteTripItem(
  token: string,
  tripId: string,
  itemId: string
): Promise<{ items: TripItemRecord[]; warnings: string[] }> {
  return apiJson(`/api/trips/${tripId}/items/${itemId}`, token, { method: "DELETE" });
}

export function searchAddPlace(
  token: string,
  tripId: string,
  query: string,
  day_index = 0
): Promise<{ item: TripItemRecord | null; items: TripItemRecord[]; warnings: string[] }> {
  return apiJson(`/api/trips/${tripId}/items/search-add`, token, {
    method: "POST",
    body: JSON.stringify({ query, day_index }),
  });
}

export function addShortlist(
  token: string,
  tripId: string,
  kind: string,
  snapshot: Record<string, unknown>
): Promise<ShortlistRecord> {
  return apiJson(`/api/trips/${tripId}/shortlist`, token, {
    method: "POST",
    body: JSON.stringify({ kind, snapshot }),
  });
}

export function refreshShortlistItem(token: string, tripId: string, itemId: string): Promise<ShortlistRecord> {
  return apiJson(`/api/trips/${tripId}/shortlist/${itemId}/refresh`, token, { method: "POST" });
}

export function deleteShortlistItem(token: string, tripId: string, itemId: string): Promise<{ deleted: boolean }> {
  return apiJson(`/api/trips/${tripId}/shortlist/${itemId}`, token, { method: "DELETE" });
}

export function replanTrip(
  token: string,
  tripId: string,
  reason = "Re-plan itinerary"
): Promise<{ pending_action: PendingActionRecord }> {
  return apiJson(`/api/trips/${tripId}/replan`, token, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

export function addExpense(
  token: string,
  tripId: string,
  payload: { category: ExpenseRecord["category"]; amount: number; currency?: string; note?: string; kind?: "planned" | "spent" }
): Promise<ExpenseRecord> {
  return apiJson(`/api/trips/${tripId}/expenses`, token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function patchExpense(
  token: string,
  tripId: string,
  expenseId: string,
  patch: { category?: ExpenseRecord["category"]; amount?: number; note?: string; kind?: "planned" | "spent" }
): Promise<ExpenseRecord> {
  return apiJson(`/api/trips/${tripId}/expenses/${expenseId}`, token, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export function recordExternalBooking(
  token: string,
  tripId: string,
  payload: { provider: string; confirmation_number: string; title: string; price: number; currency?: string; dates?: string; provider_url?: string }
): Promise<BookingRecord> {
  return apiJson(`/api/trips/${tripId}/bookings/external`, token, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function openTripExport(token: string, tripId: string): Promise<void> {
  const popup = window.open("", "_blank");
  if (popup) popup.opener = null;
  const res = await fetch(`${API_BASE}/api/trips/${tripId}/export`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!res.ok) {
    if (popup && !popup.closed) popup.close();
    throw new Error(`Export failed (HTTP ${res.status})`);
  }
  const html = await res.text();
  const url = URL.createObjectURL(new Blob([html], { type: "text/html" }));
  if (popup && !popup.closed) popup.location.href = url;
  else window.open(url, "_blank", "noopener");
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
