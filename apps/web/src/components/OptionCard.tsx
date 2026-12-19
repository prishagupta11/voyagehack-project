import { formatDurationMinutes, formatInr, formatRelativeMinutes } from "../lib/formatTripContext";

export interface OptionCardProps {
  id: string;
  kind: "flight" | "hotel" | "transfer" | "activity" | "destination" | string;
  title: string;
  subtitle?: string;
  price?: string | number | null;
  currency?: string;
  times?: string | null;
  duration_minutes?: number | null;
  stops?: number | null;
  rating?: number | null;
  availability?: string;
  source?: "simulated" | "google" | string;
  updated_minutes_ago?: number | null;
  action_label?: string;
  action_url?: string | null;
}

export function OptionCard({
  kind,
  title,
  subtitle,
  price,
  currency = "INR",
  times,
  duration_minutes,
  stops,
  rating,
  availability = "Available",
  source = "simulated",
  updated_minutes_ago = 0,
  action_label = "Select (Phase 12)",
  action_url,
}: OptionCardProps) {
  const isAvailable = availability.toLowerCase() !== "unavailable";
  const priceText = price != null ? formatInr(price, currency) : "Price varies";
  const durationText = formatDurationMinutes(duration_minutes);
  const stopsText =
    stops === null || stops === undefined ? "" : stops === 0 ? "Non-stop" : `${stops} stop${stops > 1 ? "s" : ""}`;

  return (
    <article className="min-w-0 rounded-card border border-hairline bg-panel p-3 text-xs shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded-pill bg-subtle px-2 py-0.5 text-[11px] font-medium capitalize text-muted">
              {kind}
            </span>
            <span
              className={`rounded-pill px-2 py-0.5 text-[11px] font-medium ${
                isAvailable ? "bg-ok-soft text-ok" : "bg-err-soft text-err"
              }`}
            >
              {availability}
            </span>
            <span
              className={`rounded-pill px-2 py-0.5 text-[11px] font-medium ${
                source === "simulated" ? "bg-warn-soft text-warn" : "bg-accent-soft text-accent-ink"
              }`}
            >
              {source === "simulated" ? "Simulated" : "Google"}
            </span>
          </div>
          <h4 className="mt-1.5 break-words text-sm font-semibold text-ink">{title}</h4>
          {subtitle && <p className="mt-0.5 break-words text-muted">{subtitle}</p>}
        </div>

        <div className="text-right">
          <p className="text-sm font-bold text-ink">{priceText}</p>
          {rating != null && <p className="mt-0.5 text-muted">★ {rating.toFixed(1)}</p>}
        </div>
      </div>

      {(times || durationText || stopsText) && (
        <div className="mt-2 flex flex-wrap gap-x-3 gap-y-1 text-muted">
          {times && <span>{times}</span>}
          {durationText && <span>{durationText}</span>}
          {stopsText && <span>{stopsText}</span>}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-hairline pt-2">
        <span className="text-[11px] text-muted">{formatRelativeMinutes(updated_minutes_ago)}</span>
        {action_url ? (
          <a
            href={action_url}
            target="_blank"
            rel="noopener noreferrer"
            className="rounded-input bg-accent px-3 py-1.5 font-medium text-on-accent hover:opacity-90"
          >
            {action_label}
          </a>
        ) : (
          <button
            type="button"
            disabled
            title="External booking links arrive in Phase 12"
            className="cursor-not-allowed rounded-input border border-border bg-subtle px-3 py-1.5 font-medium text-muted"
          >
            {action_label}
          </button>
        )}
      </div>
    </article>
  );
}
