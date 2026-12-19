import type { ShortlistRecord } from "../lib/api";
import { formatInr, formatRelativeMinutes } from "../lib/formatTripContext";

interface ComparePanelProps {
  items: ShortlistRecord[];
  onRefresh: (id: string) => void;
  onRemove: (id: string) => void;
  ttlSeconds?: number;
}

export function isSnapshotStale(fetchedAt: unknown, ttlSeconds = 300): boolean {
  if (!fetchedAt) return true;
  const ts = Date.parse(String(fetchedAt));
  if (Number.isNaN(ts)) return true;
  return (Date.now() - ts) / 1000 > ttlSeconds;
}

export function ComparePanel({ items, onRefresh, onRemove, ttlSeconds = 300 }: ComparePanelProps) {
  const shown = items.slice(0, 3);
  if (shown.length === 0) {
    return (
      <div className="rounded-card border border-hairline bg-surface p-3 text-xs text-muted">
        Save 2 to 3 options from chat to compare them side by side.
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs">
        <span className="font-semibold text-ink">Shortlisted &amp; Compare ({shown.length}/3)</span>
        {items.length > 3 && <span className="text-muted">Showing first 3 saved items</span>}
      </div>
      <div className="overflow-x-auto rounded-card border border-hairline bg-panel">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-hairline bg-surface text-muted">
            <tr>
              <th className="px-2.5 py-2">Option</th>
              {shown.map((item) => {
                const snap = item.snapshot;
                const stale = isSnapshotStale(snap.fetched_at, ttlSeconds);
                return (
                  <th key={item.id} className="min-w-[140px] px-2.5 py-2 font-semibold text-ink">
                    <div className="flex items-center justify-between gap-1">
                      <span className="truncate">{String(snap.title || item.kind)}</span>
                      {stale && (
                        <span className="rounded-pill bg-warn-soft px-1.5 py-0.5 text-[10px] text-warn">
                          Stale
                        </span>
                      )}
                    </div>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-hairline">
            <tr>
              <td className="px-2.5 py-2 font-medium text-muted">Price</td>
              {shown.map((it) => (
                <td key={it.id} className="px-2.5 py-2 font-semibold text-ink">
                  {it.snapshot.price != null
                    ? formatInr(String(it.snapshot.price), String(it.snapshot.currency || "INR"))
                    : "Price on provider"}
                </td>
              ))}
            </tr>
            <tr>
              <td className="px-2.5 py-2 font-medium text-muted">Times</td>
              {shown.map((it) => (
                <td key={it.id} className="px-2.5 py-2 text-ink">
                  {String(it.snapshot.times || "Flexible")}
                </td>
              ))}
            </tr>
            <tr>
              <td className="px-2.5 py-2 font-medium text-muted">Rating</td>
              {shown.map((it) => (
                <td key={it.id} className="px-2.5 py-2 text-ink">
                  {it.snapshot.rating != null ? `★ ${Number(it.snapshot.rating).toFixed(1)}` : "—"}
                </td>
              ))}
            </tr>
            <tr>
              <td className="px-2.5 py-2 font-medium text-muted">Availability</td>
              {shown.map((it) => (
                <td key={it.id} className="px-2.5 py-2 capitalize text-ink">
                  {String(it.snapshot.availability || it.snapshot.cancellation_policy || "unknown").replace("_", " ")}
                </td>
              ))}
            </tr>
            <tr>
              <td className="px-2.5 py-2 font-medium text-muted">Source</td>
              {shown.map((it) => {
                const ageMin = it.snapshot.fetched_at
                  ? Math.max(0, Math.round((Date.now() - Date.parse(String(it.snapshot.fetched_at))) / 60000))
                  : 0;
                return (
                  <td key={it.id} className="px-2.5 py-2 text-muted">
                    <span className="capitalize">{String(it.snapshot.source || "simulated")}</span> ·{" "}
                    {formatRelativeMinutes(ageMin)}
                  </td>
                );
              })}
            </tr>
            <tr>
              <td className="px-2.5 py-2 font-medium text-muted">Actions</td>
              {shown.map((it) => (
                <td key={it.id} className="px-2.5 py-2">
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={() => onRefresh(it.id)}
                      className="rounded-input border border-border px-2 py-0.5 text-[11px] text-ink hover:bg-subtle"
                    >
                      Refresh
                    </button>
                    <button
                      type="button"
                      onClick={() => onRemove(it.id)}
                      className="rounded-input border border-err px-2 py-0.5 text-[11px] text-err hover:bg-err-soft"
                    >
                      Remove
                    </button>
                  </div>
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  );
}
