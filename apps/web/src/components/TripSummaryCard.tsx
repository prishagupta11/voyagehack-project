import { formatTripContext, type TripContext } from "../lib/formatTripContext";

interface TripSummaryCardProps {
  context: TripContext | null | undefined;
  bookingCount: number;
  confirmedCount: number;
  onPromptAssistant: (prompt: string) => void;
}

export function TripSummaryCard({
  context,
  bookingCount,
  confirmedCount,
  onPromptAssistant,
}: TripSummaryCardProps) {
  const formatted = formatTripContext(context);
  const origin = context?.origin?.trim() || "Not set";
  const destination = context?.destination?.trim() || (context?.open_to_suggestions ? "Open to suggestions" : "Not set");
  const hasDates = Boolean(context?.start_date || context?.end_date || context?.duration_days || context?.flexible_dates);
  const hasBudget = Boolean(context?.budget?.amount != null || context?.budget?.level);
  const hasTravellers = Boolean(context?.sources?.travellers || (context?.travellers && (context.travellers.adults > 1 || context.travellers.children > 0)));

  const bookingStatus =
    confirmedCount > 0
      ? `${confirmedCount} confirmed`
      : bookingCount > 0
      ? `${bookingCount} pending/other`
      : "No bookings yet";

  const rows: Array<{ label: string; value: string; missing: boolean; prompt: string }> = [
    { label: "Origin", value: origin, missing: origin === "Not set", prompt: "I am travelling from Delhi." },
    { label: "Destination", value: destination, missing: destination === "Not set", prompt: "Suggest a destination for my trip." },
    { label: "Dates", value: hasDates ? formatted.dates : "Not set", missing: !hasDates, prompt: "I plan to travel tomorrow for 3 days." },
    { label: "Budget", value: hasBudget ? formatted.budget : "Not set", missing: !hasBudget, prompt: "My budget is mid-range." },
    { label: "Travellers", value: hasTravellers ? formatted.travellers : "Not set", missing: !hasTravellers, prompt: "We are 2 adults travelling." },
    { label: "Bookings", value: bookingStatus, missing: false, prompt: "" },
  ];

  return (
    <section className="rounded-card border border-hairline bg-panel p-3 text-xs" aria-label="Trip summary">
      <h3 className="font-display text-xs font-semibold uppercase tracking-wide text-muted">
        Trip Summary
      </h3>
      <dl className="mt-2 grid grid-cols-2 gap-2">
        {rows.map((r) => (
          <div key={r.label} className="min-w-0 rounded-input bg-surface p-2">
            <dt className="text-[11px] text-muted">{r.label}</dt>
            <dd className={`mt-0.5 break-words font-medium ${r.missing ? "text-warn" : "text-ink"}`}>
              {r.value}
            </dd>
            {r.missing && (
              <button
                type="button"
                onClick={() => onPromptAssistant(r.prompt)}
                className="mt-1 text-[11px] font-medium text-accent underline hover:opacity-80"
              >
                Tell assistant
              </button>
            )}
          </div>
        ))}
      </dl>
    </section>
  );
}
