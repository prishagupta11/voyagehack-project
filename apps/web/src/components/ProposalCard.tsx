import { useState } from "react";
import { approveAction, rejectAction, type PendingActionRecord } from "../lib/api";

interface ProposalCardProps {
  action: PendingActionRecord;
  token: string | null;
  onUpdated: (updated: PendingActionRecord) => void;
}

export function ProposalCard({ action, token, onUpdated }: ProposalCardProps) {
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);
  const [isError, setIsError] = useState(false);

  const isPending = action.status === "pending";
  const quotedPrice = action.payload.quoted_price ? String(action.payload.quoted_price) : null;
  const currency = action.payload.currency ? String(action.payload.currency) : "";

  async function handleDecision(decision: "approve" | "reject") {
    if (!token || busy || !isPending) return;
    setBusy(true);
    setFeedback(null);
    setIsError(false);
    try {
      if (decision === "approve") {
        const res = await approveAction(token, action.id);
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
        <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-warn">
          Simulated
        </span>
      </div>
      <p className="mt-1 text-ink">{action.summary}</p>
      {quotedPrice && (
        <p className="mt-1 text-xs text-muted">
          Quoted total: {quotedPrice} {currency}
        </p>
      )}
      <div className="mt-3 flex flex-wrap items-center gap-2">
        <button
          type="button"
          disabled={!isPending || busy || !token}
          onClick={() => void handleDecision("approve")}
          className="rounded-md bg-accent px-3 py-1.5 text-xs font-medium text-white hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {busy ? "Processing..." : "Approve"}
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
