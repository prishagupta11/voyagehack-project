export interface TripContext {
  origin?: string | null;
  destination?: string | null;
  open_to_suggestions?: boolean;
  start_date?: string | null;
  end_date?: string | null;
  duration_days?: number | null;
  flexible_dates?: boolean;
  travellers?: { adults: number; children: number };
  budget?: { amount?: number | string | null; currency?: string; level?: "budget" | "mid" | "premium" | null };
  accommodation_pref?: string | null;
  transport_pref?: string | null;
  interests?: string[];
  pace?: "relaxed" | "balanced" | "packed" | null;
  constraints?: string[];
  sources?: Record<string, "user" | "inferred">;
  version?: number;
}

export interface FormattedTripContext {
  route: string;
  dates: string;
  travellers: string;
  budget: string;
  preferences: string;
}

const DATE_FMT = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  year: "numeric",
});

export function formatTripDate(iso: string | null | undefined): string {
  if (!iso) return "";
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso.trim());
  if (!m) return iso;
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  return Number.isNaN(d.getTime()) ? iso : DATE_FMT.format(d);
}

export function formatInr(amount: number | string | null | undefined, currency = "INR"): string {
  if (amount === null || amount === undefined || amount === "") return "";
  const num = Number(amount);
  if (Number.isNaN(num)) return String(amount);
  const code = currency || "INR";
  try {
    return new Intl.NumberFormat("en-IN", {
      style: "currency",
      currency: code,
      maximumFractionDigits: 0,
    }).format(num);
  } catch {
    return `${code} ${num.toLocaleString("en-IN")}`;
  }
}

export function formatTravellers(t?: { adults: number; children: number } | null): string {
  const adults = t?.adults ?? 1;
  const children = t?.children ?? 0;
  const parts = [`${adults} ${adults === 1 ? "adult" : "adults"}`];
  if (children > 0) parts.push(`${children} ${children === 1 ? "child" : "children"}`);
  return parts.join(", ");
}

export function formatTripContext(ctx: TripContext | null | undefined): FormattedTripContext {
  if (!ctx) {
    return {
      route: "Destination undecided",
      dates: "Dates not set",
      travellers: "1 adult",
      budget: "Budget not set",
      preferences: "",
    };
  }

  const origin = ctx.origin?.trim();
  const dest = ctx.destination?.trim();
  let route = "Destination undecided";
  if (origin && dest) route = `${origin} → ${dest}`;
  else if (dest) route = dest;
  else if (origin) route = `From ${origin}`;
  else if (ctx.open_to_suggestions) route = "Open to destination suggestions";

  const start = formatTripDate(ctx.start_date);
  const end = formatTripDate(ctx.end_date);
  let dates = ctx.flexible_dates ? "Flexible dates" : "Dates not set";
  if (start && end) dates = `${start} – ${end}`;
  else if (start && ctx.duration_days) dates = `${start} (${ctx.duration_days} days)`;
  else if (start) dates = `From ${start}`;
  else if (ctx.duration_days) dates = `${ctx.duration_days} days`;
  if (ctx.flexible_dates && (start || ctx.duration_days)) dates += " (flexible)";

  const travellers = formatTravellers(ctx.travellers);

  const b = ctx.budget;
  const levelLabel = b?.level ? b.level.charAt(0).toUpperCase() + b.level.slice(1) : "";
  const amountLabel = b?.amount != null ? formatInr(b.amount, b.currency || "INR") : "";
  const budget = [amountLabel, levelLabel].filter(Boolean).join(" · ") || "Budget not set";

  const prefParts = [
    ctx.pace ? `${ctx.pace} pace` : "",
    ctx.accommodation_pref || "",
    ctx.transport_pref || "",
    ...(ctx.interests || []),
    ...(ctx.constraints || []),
  ].filter(Boolean);

  return { route, dates, travellers, budget, preferences: prefParts.join(" · ") };
}

export function formatDurationMinutes(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined || Number.isNaN(minutes)) return "";
  const hrs = Math.floor(minutes / 60);
  const mins = Math.round(minutes % 60);
  if (hrs <= 0) return `${mins}m`;
  return mins > 0 ? `${hrs}h ${mins}m` : `${hrs}h`;
}

export function formatRelativeMinutes(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined || minutes <= 0) return "Updated just now";
  if (minutes < 60) return `Updated ${Math.round(minutes)} min ago`;
  const hrs = Math.round(minutes / 60);
  return `Updated ${hrs} hr ago`;
}
