import { useState, type FormEvent } from "react";
import { formatDurationMinutes, formatInr, formatRelativeMinutes } from "../lib/formatTripContext";

export interface ExternalBookingDraft {
  provider: string;
  confirmation_number: string;
  title: string;
  price: number;
  dates: string;
  provider_url?: string;
}

export interface OptionCardProps {
  id: string;
  kind: "flight" | "flights" | "hotel" | "hotels" | "buses" | "trains" | "transfer" | "activity" | "destination" | string;
  offer_kind?: "offer" | "listing";
  title: string;
  subtitle?: string;
  price?: string | number | null;
  currency?: string;
  times?: string | null;
  duration_minutes?: number | null;
  stops?: number | null;
  rating?: number | null;
  availability?: "available" | "limited" | "sold_out" | "unknown" | string;
  is_live?: boolean;
  is_test_data?: boolean;
  is_redirect?: boolean;
  stale?: boolean;
  source?: "live" | "simulated" | "test_data" | "google" | "external" | string;
  updated_minutes_ago?: number | null;
  action_label?: string | null;
  action_url?: string | null;
  selected?: boolean;
  onFocus?: () => void;
  onSave?: () => void;
  onRecordBooking?: (draft: ExternalBookingDraft) => void;
}

export function OptionCard({
  kind,
  offer_kind = "offer",
  title,
  subtitle,
  price,
  currency = "INR",
  times,
  duration_minutes,
  stops,
  rating,
  availability = "available",
  is_live = false,
  is_test_data = false,
  is_redirect = false,
  stale = false,
  source = "simulated",
  updated_minutes_ago = 0,
  action_label,
  action_url,
  selected = false,
  onFocus,
  onSave,
  onRecordBooking,
}: OptionCardProps) {
  const [bookingOpen, setBookingOpen] = useState(false);
  const [bkProvider, setBkProvider] = useState(subtitle?.replace("External search · ", "") || "");
  const [bkRef, setBkRef] = useState("");
  const [bkPrice, setBkPrice] = useState(price != null ? String(price) : "");
  const [bkDates, setBkDates] = useState("");
  const [saved, setSaved] = useState(false);

  function submitBooking(e: FormEvent) {
    e.preventDefault();
    if (!onRecordBooking || !bkProvider.trim() || !bkRef.trim()) return;
    onRecordBooking({
      provider: bkProvider.trim(),
      confirmation_number: bkRef.trim(),
      title,
      price: Number(bkPrice) || 0,
      dates: bkDates.trim(),
      provider_url: action_url || undefined,
    });
    setBookingOpen(false);
    setBkRef("");
  }
  const availLow = availability.toLowerCase();
  const availClass =
    availLow === "available"
      ? "bg-ok-soft text-ok"
      : availLow === "limited"
      ? "bg-warn-soft text-warn"
      : availLow === "sold_out" || availLow === "unavailable"
      ? "bg-err-soft text-err"
      : "bg-subtle text-muted";

  const isSimulated = !is_live && !is_redirect && !is_test_data;
  const sourceLabel = is_redirect
    ? "External"
    : is_test_data
    ? "Test data"
    : isSimulated
    ? "Simulated"
    : source === "google"
    ? "Google"
    : "Live";
  const sourceClass =
    isSimulated || is_test_data ? "bg-warn-soft text-warn" : "bg-accent-soft text-accent-ink";

  const priceText = is_redirect
    ? ""
    : offer_kind === "listing" && price == null
    ? "Price on provider"
    : price != null
    ? formatInr(price, currency)
    : "Price varies";
  const durationText = formatDurationMinutes(duration_minutes);
  const stopsText =
    stops === null || stops === undefined ? "" : stops === 0 ? "Non-stop" : `${stops} stop${stops > 1 ? "s" : ""}`;

  return (
    <article
      onClick={onFocus}
      className={`min-w-0 rounded-card border bg-panel p-3 text-xs shadow-sm ${
        selected ? "border-accent bg-accent-soft" : "border-hairline"
      } ${onFocus ? "cursor-pointer hover:border-accent" : ""}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="rounded-pill bg-subtle px-2 py-0.5 text-[11px] font-medium capitalize text-muted">
              {kind}
            </span>
            {!is_redirect && (
              <span className={`rounded-pill px-2 py-0.5 text-[11px] font-medium capitalize ${availClass}`}>
                {availability.replace("_", " ")}
              </span>
            )}
            <span className={`rounded-pill px-2 py-0.5 text-[11px] font-medium ${sourceClass}`}>
              {sourceLabel}
            </span>
            {stale && (
              <span className="rounded-pill bg-warn-soft px-2 py-0.5 text-[11px] font-medium text-warn">
                Stale
              </span>
            )}
          </div>
          <h4 className="mt-1.5 break-words text-sm font-semibold text-ink">{title}</h4>
          {subtitle && <p className="mt-0.5 break-words text-muted">{subtitle}</p>}
        </div>

        <div className="text-right">
          {priceText && <p className="text-sm font-bold text-ink">{priceText}</p>}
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
        <div className="flex flex-wrap items-center gap-1.5">
          {onSave && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                onSave();
                setSaved(true);
              }}
              className="rounded-input border border-border bg-surface px-2.5 py-1 font-medium text-ink hover:bg-subtle"
            >
              {saved ? "Saved" : "Save"}
            </button>
          )}
          {is_redirect && onRecordBooking && (
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation();
                setBookingOpen((v) => !v);
              }}
              className="rounded-input border border-accent bg-panel px-2.5 py-1 font-medium text-accent hover:bg-accent-soft"
            >
              I booked this
            </button>
          )}
          {!isSimulated && !is_test_data && action_url && (
            <a
              href={action_url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={(e) => e.stopPropagation()}
              className="rounded-input bg-accent px-3 py-1.5 font-medium text-on-accent hover:opacity-90"
            >
              {action_label || (is_redirect ? title : "Book")}
            </a>
          )}
        </div>
      </div>

      {bookingOpen && (
        <form
          onSubmit={submitBooking}
          onClick={(e) => e.stopPropagation()}
          className="mt-2 grid grid-cols-2 gap-1.5 rounded-input border border-hairline bg-surface p-2"
        >
          <input
            required
            placeholder="Provider"
            value={bkProvider}
            onChange={(e) => setBkProvider(e.target.value)}
            className="rounded-input border border-border bg-panel px-2 py-1 text-ink"
          />
          <input
            required
            placeholder="Confirmation #"
            value={bkRef}
            onChange={(e) => setBkRef(e.target.value)}
            className="rounded-input border border-border bg-panel px-2 py-1 text-ink"
          />
          <input
            type="number"
            min={0}
            placeholder="Price (INR)"
            value={bkPrice}
            onChange={(e) => setBkPrice(e.target.value)}
            className="rounded-input border border-border bg-panel px-2 py-1 text-ink"
          />
          <input
            placeholder="Dates (e.g. Dec 20–24)"
            value={bkDates}
            onChange={(e) => setBkDates(e.target.value)}
            className="rounded-input border border-border bg-panel px-2 py-1 text-ink"
          />
          <div className="col-span-2 flex justify-end gap-1.5">
            <button
              type="button"
              onClick={() => setBookingOpen(false)}
              className="rounded-input border border-border px-2 py-1 text-muted"
            >
              Cancel
            </button>
            <button type="submit" className="rounded-input bg-accent px-2.5 py-1 text-on-accent">
              Save booking
            </button>
          </div>
        </form>
      )}
    </article>
  );
}
