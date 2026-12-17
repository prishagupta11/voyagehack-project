export interface AreaInsightData {
  place_id: string;
  title: string;
  rating: number | null;
  review_count: number;
  strengths: string[];
  recurring_complaints: string[];
  walkability_hint: string;
  disclaimer: string;
}

export interface CompareOptionRow {
  id: string;
  title: string;
  price: string;
  currency: string;
  rating: number | null;
  location: string;
  cancellation_policy: string;
  distance_to_main_sights_km: number;
  source: string;
}

export function HotelTrustCard({ insight }: { insight: AreaInsightData }) {
  return (
    <div className="rounded-lg border border-border bg-surface p-3 text-xs">
      <div className="flex items-center justify-between gap-2">
        <span className="font-semibold text-ink">{insight.title}</span>
        {insight.rating !== null && (
          <span className="text-muted">
            ★ {insight.rating} ({insight.review_count} reviews)
          </span>
        )}
      </div>
      <p className="mt-1 text-muted">{insight.walkability_hint}</p>
      <div className="mt-2 space-y-1">
        {insight.strengths.map((s) => (
          <p key={s} className="text-ok">
            + {s}
          </p>
        ))}
        {insight.recurring_complaints.map((c) => (
          <p key={c} className="text-warn">
            - {c}
          </p>
        ))}
      </div>
      <p className="mt-2 border-t border-border pt-1.5 text-[11px] text-muted">
        {insight.disclaimer}
      </p>
    </div>
  );
}

export function CompareTable({ options }: { options: CompareOptionRow[] }) {
  if (options.length === 0) return null;
  return (
    <div className="overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-left text-xs">
        <thead className="border-b border-border bg-panel text-muted">
          <tr>
            <th className="px-2.5 py-2">Option</th>
            <th className="px-2.5 py-2">Price</th>
            <th className="px-2.5 py-2">Rating</th>
            <th className="px-2.5 py-2">Policy</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {options.map((opt) => (
            <tr key={opt.id}>
              <td className="px-2.5 py-2 font-medium text-ink">
                {opt.title}
                {opt.source === "simulated" && (
                  <span className="ml-1 rounded bg-amber-100 px-1 text-[10px] text-warn">
                    Simulated
                  </span>
                )}
              </td>
              <td className="px-2.5 py-2 text-ink">
                {opt.price} {opt.currency}
              </td>
              <td className="px-2.5 py-2 text-muted">{opt.rating ?? "—"}</td>
              <td className="px-2.5 py-2 text-muted">{opt.cancellation_policy}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
