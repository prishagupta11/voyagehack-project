import type { ChatMessage } from "../hooks/useChatStream";
import type { PendingActionRecord } from "../lib/api";
import { ProposalCard } from "./ProposalCard";

interface MessageListProps {
  messages: ChatMessage[];
  streaming: boolean;
  token: string | null;
  onQuickReply: (text: string) => void;
  onProposalUpdated: (action: PendingActionRecord) => void;
}

export function MessageList({
  messages,
  streaming,
  token,
  onQuickReply,
  onProposalUpdated,
}: MessageListProps) {
  if (messages.length === 0) {
    return (
      <div className="flex flex-1 items-center justify-center p-card text-center text-sm text-muted">
        <div className="max-w-sm space-y-2">
          <p className="font-medium text-ink">Start planning your next trip</p>
          <p>
            Tell me where you want to go, your dates, travellers, and budget—or ask for destination
            ideas.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
      {messages.map((msg, idx) => {
        const isLastAssistant = msg.role === "assistant" && idx === messages.length - 1;
        return (
          <div
            key={msg.id}
            className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
          >
            <div
              className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm shadow-sm ${
                msg.role === "user"
                  ? "bg-accent text-white"
                  : "border border-border bg-panel text-ink"
              }`}
            >
              {msg.tools.length > 0 && (
                <div className="mb-2 space-y-1">
                  {msg.tools.map((tool, tIdx) => (
                    <div
                      key={`${tool.name}-${tIdx}`}
                      className="flex items-center gap-2 rounded-md bg-surface px-2.5 py-1 text-xs text-muted"
                    >
                      <span
                        className={`h-2 w-2 rounded-full ${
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

              {msg.text ? (
                <p className="whitespace-pre-wrap break-words">{msg.text}</p>
              ) : isLastAssistant && streaming ? (
                <p className="text-xs text-muted">Thinking...</p>
              ) : null}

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
                    className="rounded-full border border-accent bg-panel px-3 py-1 text-xs font-medium text-accent hover:bg-sky-50"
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
