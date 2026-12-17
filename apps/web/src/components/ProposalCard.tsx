import { useState } from "react";
import { approveAction, rejectAction, type PendingActionRecord } from "../lib/api";

interface ProposalCardProps {
  action: PendingActionRecord;
  token: string | null;
  onUpdated: (updated: PendingActionRecord) => void;
}

interface DiffChangeRow {
  item_id: string;
  title: string;
  before: Record<string, unknown>;
  after: Record<string, unknown>;
  independent?: boolean;
}

interface RebookOption {
  offer_id: string;
  title: string;
  price: string;
  currency: string;
  price_delta: string;
  tradeoff: string;
}

export function ProposalCard({ action, token, onUpdated }: ProposalCardProps) {
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [isError, setIsError] = useState(false);

  const rebookOptions = (action.payload.options as RebookOption[] | undefined) ?? [];
  const [selectedOfferId, setSelectedOfferId] = useState<string>(
    rebookOptions[0]?.offer_id ?? ""
  );
  const [excludedIds, setExcludedIds] = useState<string[]>([]);

  const isPending = action.status === "pending";
  const quotedPrice = action.payload.quoted_price ? String(action.payload.quoted_price) : null;
  const currency = action.payload.currency ? String(action.payload.currency) : "";
  const diff = action.payload.diff as
    | {
        changed?: DiffChangeRow[];
        added?: Array<{ place_id?: string; details?: { title?: string }; independent?: boolean }>;
        removed?: Array<{ item_id: string; title: string }>;
        price_delta?: string;
        currency?: string;
        unsatisfied?: string[];
      }
    | undefined;
  const dependents =
    (action.payload.dependent_items as Array<{ item_id: string; title: string }> | undefined) ?? [];

  function toggleExcluded(id: string) {
    setExcludedIds((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  async function handleDecision(decision: "approve" | "reject") {
    if (!token || busy || !isPending) return;
    setBusy(true);
    setFeedback(null);
    setIsError(false);
    try {
      if (decision === "approve") {
        const res = await approveAction(token, action.id, {
          selected_offer_id: selectedOfferId || undefined,
          excluded_item_ids: excludedIds.length > 0 ? excludedIds : undefined,
        });
        onUpdated(res.action);
        setFeedback(res.idempotent ? "Already approved." : "Approved and executed.");
      } else {
        const updated = await rejectAction(token, action.id);
        onUpdated(updated);
        setFeedback("Rejected.");
      }
    } catch (err: unknown) {
      setIsError(true);
      setFeedback(err instanceof Error ? err.message : "Action failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div
      className="mt-3 rounded-lg border border-border bg-surface p-3 text-sm"
      role="region"
      aria-label="Action approval proposal"
    >
      <div className="flex items-center justify-between gap-2">
        <span className="font-semibold text-ink">{action.kind.replace(/_/g, " ")}</span>
        <div className="flex items-center gap-1.5">
          {diff?.price_delta && (
            <span className="rounded-full bg-panel px-2 py-0.5 text-xs font-medium text-ink">
              Delta: {diff.price_delta} {diff.currency}
            </span>
          )}
          <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-warn">
            Simulated
          </span>
        </div>
      </div>
      <p className="mt-1 text-ink">{action.summary}</p>
      {quotedPrice && !diff && (
        <p className="mt-1 text-xs text-muted">
          Quoted total: {quotedPrice} {currency}
        </p>
      )}

      {diff && (
        <div className="mt-2 space-y-1.5 rounded border border-border bg-panel p-2 text-xs">
          {(diff.changed || []).map((row) => (
            <div key={row.item_id} className="flex flex-col border-b border-border pb-1 last:border-0">
              <span className="font-medium text-ink">{row.title}</span>
              <span className="text-muted">Before: {JSON.stringify(row.before)}</span>
              <span className="text-ok">After: {JSON.stringify(row.after)}</span>
            </div>
          ))}
          {(diff.added || []).map((add, idx) => (
            <div key={add.place_id || idx} className="text-ok">
              + Add: {String(add.details?.title || add.place_id || "item")}
            </div>
          ))}
          {(diff.removed || []).map((rem) => (
            <label key={rem.item_id} className="flex items-center gap-2 text-err">
              <input
                type="checkbox"
                checked={!excludedIds.includes(rem.item_id)}
                onChange={() => toggleExcluded(rem.item_id)}
                disabled={!isPending || busy}
              />
              <span>Remove: {rem.title}</span>
            </label>
          ))}
          {(diff.unsatisfied || []).map((u) => (
            <p key={u} className="font-medium text-warn">
              Conflict: {u}
            </p>
          ))}
        </div>
      )}

      {rebookOptions.length > 0 && (
        <div className="mt-2 space-y-1 text-xs">
          {rebookOptions.map((opt) => (
            <label
              key={opt.offer_id}
              className="flex items-center gap-2 rounded border border-border bg-panel p-2"
            >
              <input
                type="radio"
                name={`rebook-${action.id}`}
                checked={selectedOfferId === opt.offer_id}
                onChange={() => setSelectedOfferId(opt.offer_id)}
                disabled={!isPending || busy}
              />
              <span className="font-medium text-ink">{opt.title}</span>
              <span className="text-muted">({opt.tradeoff})</span>
            </label>
          ))}
        </div>
      )}

      {dependents.length > 0 && (
        <div className="mt-2 rounded border border-amber-200 bg-amber-50 p-2 text-xs text-warn">
          Dependent items affected: {dependents.map((d) => d.title).join(", ")}
        </div>
      )}

      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          type="button"
          disabled={!isPending || busy || !token}
          onClick={() => void handleDecision("approve")}
          className="rounded-md bg-accent px-3 py-1.5 text-xs font-medium text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "Processing..." : diff ? "Approve all" : "Approve"}
        </button>
        <button
          type="button"
          disabled={!isPending || busy || !token}
          onClick={() => void handleDecision("reject")}
          className="rounded-md border border-border bg-panel px-3 py-1.5 text-xs font-medium text-ink hover:bg-slate-100 disabled:cursor-not-allowed disabled:opacity-50"
        >
          Reject
        </button>
        <span className="text-xs font-medium capitalize text-muted">Status: {action.status}</span>
      </div>
      {feedback && (
        <p className={`mt-2 text-xs font-medium ${isError ? "text-err" : "text-ok"}`}>
          {feedback}
        </p>
      )}
    </div>
  );
}
