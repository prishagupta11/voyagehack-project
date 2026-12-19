import type { ChatMessage, FocusTarget, UiBlock } from "../hooks/useChatStream";
import type { PendingActionRecord } from "../lib/api";
import { formatInr } from "../lib/formatTripContext";
import type { ExternalBookingDraft, OptionCardProps } from "./OptionCard";
import { OptionsResultList } from "./OptionsResultList";
import { ProposalCard } from "./ProposalCard";

export const EXAMPLE_PROMPTS = [
  "Plan a 4-day trip from Delhi to Manali",
  "Suggest warm beach destinations in India for mid-range budget",
  "Compare mid-range hotels in Goa for 2 adults",
] as const;

interface MessageListProps {
  messages: ChatMessage[];
  streaming: boolean;
  token: string | null;
  missingRequired?: string[];
  focusedId?: string | null;
  onFocusItem?: (target: FocusTarget) => void;
  onSaveOption?: (item: OptionCardProps) => void;
  onRecordBooking?: (draft: ExternalBookingDraft) => void;
  onQuickReply: (text: string) => void;
  onProposalUpdated: (action: PendingActionRecord) => void;
}

function renderBlock(
  block: UiBlock,
  idx: number,
  onQuickReply: (text: string) => void,
  focusedId?: string | null,
  onFocusItem?: (target: FocusTarget) => void,
  onSaveOption?: (item: OptionCardProps) => void,
  onRecordBooking?: (draft: ExternalBookingDraft) => void
) {
  if (block.type === "options") {
    return (
      <OptionsResultList
        key={`opt-${idx}`}
        title={block.title}
        items={block.items}
        providerErrors={block.provider_errors}
        focusedId={focusedId}
        onFocusItem={onFocusItem}
        onSaveOption={onSaveOption}
        onRecordBooking={onRecordBooking}
        onRefresh={() => onQuickReply("Refresh options with live prices (bypass cache).")}
      />
    );
  }
  if (block.type === "itinerary_day") {
    const byDay = new Map<number, Array<Record<string, unknown>>>();
    for (const item of block.items) {
      const day = Number(item.day_index ?? 0);
      const list = byDay.get(day) ?? [];
      list.push(item);
      byDay.set(day, list);
    }
    return (
      <div key={`itin-${idx}`} className="mt-2 space-y-2">
        {Array.from(byDay.entries())
          .sort((a, b) => a[0] - b[0])
          .map(([day, list]) => (
            <div key={day} className="rounded-card border border-hairline bg-surface p-2.5 text-xs">
              <p className="font-semibold text-ink">Day {day + 1}</p>
              <ul className="mt-1.5 space-y-1.5">
                {list.map((it, i) => {
                  const details = (it.details as Record<string, unknown> | undefined) ?? {};
                  const travelMin = Number(details.travel_minutes_from_prev ?? 0);
                  const rating = details.rating != null ? Number(details.rating) : null;
                  return (
                    <li key={String(it.id ?? i)} className="border-l-2 border-accent pl-2">
                      {i > 0 && travelMin > 0 && (
                        <span className="block text-[11px] text-muted">↓ {travelMin} min travel</span>
                      )}
                      <span className="font-medium text-ink">{String(details.title || it.type || "Stop")}</span>
                      {rating != null && !Number.isNaN(rating) && (
                        <span className="ml-2 text-[11px] text-muted">★ {rating.toFixed(1)}</span>
                      )}
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
      </div>
    );
  }
  if (block.type === "summary") {
    const total = block.summary.total_estimated ?? block.summary.total ?? block.summary.planned;
    const currency = String(block.summary.currency || "INR");
    return (
      <div key={`sum-${idx}`} className="mt-2 rounded-card border border-hairline bg-surface p-2.5 text-xs">
        <p className="font-semibold text-ink">{block.title || "Cost Estimate"}</p>
        {total != null && (
          <p className="mt-1 text-sm font-bold text-ink">{formatInr(String(total), currency)}</p>
        )}
      </div>
    );
  }
  return null;
}

export function MessageList({
  messages,
  streaming,
  token,
  missingRequired = [],
  focusedId,
  onFocusItem,
  onSaveOption,
  onRecordBooking,
  onQuickReply,
  onProposalUpdated,
}: MessageListProps) {
  if (messages.length === 0) {
    return (
      <div className="flex flex-1 flex-col items-center justify-center p-card text-center text-sm text-muted">
        <div className="max-w-md space-y-3">
          <p className="font-display text-base font-semibold text-ink">Start planning your next trip</p>
          <p>
            Share your origin, destination, dates, travellers, and budget—or try one of these prompts:
          </p>
          <div className="flex flex-col gap-2 pt-1">
            {EXAMPLE_PROMPTS.map((prompt) => (
              <button
                key={prompt}
                type="button"
                onClick={() => onQuickReply(prompt)}
                className="rounded-input border border-border bg-panel px-3 py-2 text-left text-xs font-medium text-ink hover:border-accent hover:bg-accent-soft"
              >
                {prompt}
              </button>
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
      {missingRequired.length > 0 && !streaming && (
        <div className="rounded-card border border-hairline bg-accent-soft px-3 py-2 text-xs text-accent-ink">
          <span className="font-semibold">Still needed:</span> {missingRequired.join(", ")}
        </div>
      )}

      {messages.map((msg, idx) => {
        const isLastAssistant = msg.role === "assistant" && idx === messages.length - 1;
        const hasRunningTool = msg.tools.some((t) => t.status === "running");
        return (
          <div
            key={msg.id}
            className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
          >
            <div
              className={`max-w-[92%] min-w-0 rounded-card px-4 py-2.5 text-sm shadow-sm ${
                msg.role === "user"
                  ? "bg-accent text-on-accent"
                  : "w-full border border-hairline bg-panel text-ink"
              }`}
            >
              {msg.tools.length > 0 && (
                <div className="mb-2 space-y-1">
                  {msg.tools.map((tool, tIdx) => (
                    <div
                      key={`${tool.name}-${tIdx}`}
                      className="flex items-center gap-2 rounded-input bg-surface px-2.5 py-1 text-xs text-muted"
                    >
                      <span
                        className={`h-2 w-2 shrink-0 rounded-pill ${
                          tool.status === "running" ? "animate-pulse bg-accent" : "bg-ok"
                        }`}
                      />
                      {tool.status === "running" ? (
                        <span>{tool.label}</span>
                      ) : (
                        <span className="truncate">
                          <strong className="font-medium text-ink">{tool.name}:</strong>{" "}
                          {tool.summary || "done"}
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {hasRunningTool && (
                <div className="my-2 space-y-2" aria-label="Loading results">
                  <div className="h-14 animate-pulse rounded-card bg-subtle" />
                  <div className="h-14 animate-pulse rounded-card bg-subtle" />
                </div>
              )}

              {msg.text ? (
                <p className="whitespace-pre-wrap break-words">{msg.text}</p>
              ) : isLastAssistant && streaming && !hasRunningTool ? (
                <p className="text-xs text-muted">Thinking...</p>
              ) : null}

              {msg.uiBlocks.map((b, bIdx) =>
                renderBlock(b, bIdx, onQuickReply, focusedId, onFocusItem, onSaveOption, onRecordBooking)
              )}

              {msg.proposals.map((action) => (
                <ProposalCard
                  key={action.id}
                  action={action}
                  token={token}
                  onUpdated={onProposalUpdated}
                />
              ))}
            </div>

            {isLastAssistant && !streaming && msg.suggestions.length > 0 && (
              <div className="mt-2 flex flex-wrap gap-2">
                {msg.suggestions.map((suggestion) => (
                  <button
                    key={suggestion}
                    type="button"
                    onClick={() => onQuickReply(suggestion)}
                    className="rounded-pill border border-accent bg-panel px-3 py-1 text-xs font-medium text-accent hover:bg-accent-soft"
                  >
                    {suggestion}
                  </button>
                ))}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
