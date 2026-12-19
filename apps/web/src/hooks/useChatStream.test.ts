import { describe, expect, it } from "vitest";
import { chatReducer, initialChatState, parseSseChunk } from "./useChatStream";

describe("parseSseChunk", () => {
  it("handles partial SSE chunks across reads", () => {
    const first = parseSseChunk("event: tool_start\ndata: {\"name\":\"search_hot");
    expect(first.events).toEqual([]);
    expect(first.rest).toBe("event: tool_start\ndata: {\"name\":\"search_hot");

    const second = parseSseChunk(
      first.rest + "els\",\"label\":\"Searching hotels in Goa...\"}\n\nevent: done\ndata: {\"conversation_id\":\"c1\"}\n\n"
    );
    expect(second.rest).toBe("");
    expect(second.events).toEqual([
      { type: "tool_start", data: { name: "search_hotels", label: "Searching hotels in Goa..." } },
      { type: "done", data: { conversation_id: "c1" } },
    ]);
  });
});

describe("chatReducer", () => {
  it("applies events in order and updates tool chips, proposals, suggestions, and done", () => {
    let state = chatReducer(initialChatState, { type: "start_send", text: "Plan Goa" });
    expect(state.streaming).toBe(true);
    expect(state.messages).toHaveLength(2);

    state = chatReducer(state, {
      type: "sse",
      event: { type: "tool_start", data: { name: "search_hotels", label: "Searching hotels in Goa..." } },
    });
    expect(state.messages[1].tools[0].status).toBe("running");

    state = chatReducer(state, {
      type: "sse",
      event: { type: "tool_result", data: { name: "search_hotels", summary: "Found 2 hotels" } },
    });
    expect(state.messages[1].tools[0].status).toBe("done");
    expect(state.messages[1].tools[0].summary).toBe("Found 2 hotels");

    state = chatReducer(state, {
      type: "sse",
      event: {
        type: "proposal",
        data: {
          pending_action: {
            id: "act-1",
            trip_id: "trip-1",
            kind: "book_trip",
            summary: "Book Taj Fort Aguada (simulated)",
            payload: { quoted_price: "14500.00", currency: "INR" },
            status: "pending",
            expires_at: "2026-12-17T21:00:00Z",
            created_at: "2026-12-17T20:30:00Z",
          },
        },
      },
    });
    expect(state.messages[1].proposals).toHaveLength(1);

    state = chatReducer(state, {
      type: "sse",
      event: {
        type: "text_delta",
        data: { text: "What is your budget?", suggestions: ["Budget-friendly", "Mid-range", "Luxury"] },
      },
    });
    expect(state.messages[1].text).toBe("What is your budget?");
    expect(state.messages[1].suggestions).toEqual(["Budget-friendly", "Mid-range", "Luxury"]);

    state = chatReducer(state, {
      type: "sse",
      event: { type: "done", data: { conversation_id: "conv-1" } },
    });
    expect(state.streaming).toBe(false);
    expect(state.conversationId).toBe("conv-1");
  });

  it("handles error event and stops streaming", () => {
    let state = chatReducer(initialChatState, { type: "start_send", text: "Hello" });
    state = chatReducer(state, {
      type: "sse",
      event: { type: "error", data: { message: "Agent turn failed" } },
    });
    expect(state.streaming).toBe(false);
    expect(state.error).toBe("Agent turn failed");
    expect(state.lastUserText).toBe("Hello");
  });

  it("updates tripContext and title on context_update SSE event", () => {
    let state = chatReducer(initialChatState, { type: "start_send", text: "Plan Manali" });
    state = chatReducer(state, {
      type: "sse",
      event: {
        type: "context_update",
        data: {
          trip_id: "trip-1",
          title: "Delhi to Manali Trip",
          context: { origin: "Delhi", destination: "Manali" },
        },
      },
    });
    expect(state.tripId).toBe("trip-1");
    expect(state.contextTitle).toBe("Delhi to Manali Trip");
    expect(state.tripContext?.destination).toBe("Manali");
    expect(state.tripUpdateCount).toBe(1);
  });
});
