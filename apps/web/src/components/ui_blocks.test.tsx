import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import { ItineraryPanel } from "./ItineraryPanel";
import { EXAMPLE_PROMPTS, MessageList } from "./MessageList";
import { OptionCard } from "./OptionCard";
import { OptionsResultList } from "./OptionsResultList";
import { TripSummaryCard } from "./TripSummaryCard";

const ISO_TS_RE = /\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/;

describe("UI blocks and states", () => {
  it("renders OptionCard without raw JSON or ISO timestamps", () => {
    const html = renderToStaticMarkup(
      <OptionCard
        id="flt-1"
        kind="flight"
        title="IndiGo 6E-2041 DEL -> GOI"
        subtitle="IndiGo"
        price="5400.00"
        currency="INR"
        times="08:00 – 10:35"
        duration_minutes={155}
        stops={0}
        rating={4.5}
        availability="Available"
        source="simulated"
        updated_minutes_ago={5}
      />
    );
    expect(html).toContain("IndiGo 6E-2041");
    expect(html).toContain("₹5,400");
    expect(html).toContain("2h 35m");
    expect(html).toContain("Non-stop");
    expect(html).toContain("Updated 5 min ago");
    expect(html).toContain("Simulated");
    expect(html).toContain("Select (Phase 12)");
    expect(html).not.toMatch(ISO_TS_RE);
    expect(html).not.toContain('{"');
  });

  it("renders OptionsResultList filter controls and unavailable state", () => {
    const emptyHtml = renderToStaticMarkup(<OptionsResultList title="Flights" items={[]} />);
    expect(emptyHtml).toContain("Flights unavailable");

    const listHtml = renderToStaticMarkup(
      <OptionsResultList
        title="Flight options"
        items={[
          { id: "1", kind: "flight", title: "IndiGo", price: 5400, duration_minutes: 155, stops: 0 },
        ]}
      />
    );
    expect(listHtml).toContain("Sort by");
    expect(listHtml).toContain("Max stops");
    expect(listHtml).toContain("Max price");
  });

  it("renders TripSummaryCard with Not set and Tell assistant prompts for missing fields", () => {
    const html = renderToStaticMarkup(
      <TripSummaryCard
        context={{ origin: "Delhi", destination: "Manali" }}
        bookingCount={0}
        confirmedCount={0}
        onPromptAssistant={vi.fn()}
      />
    );
    expect(html).toContain("Delhi");
    expect(html).toContain("Manali");
    expect(html).toContain("Not set");
    expect(html).toContain("Tell assistant");
    expect(html).not.toMatch(ISO_TS_RE);
  });

  it("renders MessageList empty state (3 prompts), skeleton loader, and ItineraryPanel", () => {
    const emptyHtml = renderToStaticMarkup(
      <MessageList messages={[]} streaming={false} token={null} onQuickReply={vi.fn()} onProposalUpdated={vi.fn()} />
    );
    for (const p of EXAMPLE_PROMPTS) expect(emptyHtml).toContain(p);

    const skelHtml = renderToStaticMarkup(
      <MessageList
        messages={[
          {
            id: "a1",
            role: "assistant",
            text: "",
            tools: [{ name: "search_flights", label: "Searching flights...", status: "running" }],
            uiBlocks: [],
            proposals: [],
            suggestions: [],
          },
        ]}
        streaming={true}
        token={null}
        onQuickReply={vi.fn()}
        onProposalUpdated={vi.fn()}
      />
    );
    expect(skelHtml).toContain("Loading results");

    const itinHtml = renderToStaticMarkup(
      <ItineraryPanel
        items={[
          {
            id: "i1",
            trip_id: "t1",
            type: "activity",
            day_index: 0,
            order_index: 0,
            start_time: "2026-12-20T09:00:00Z",
            end_time: "2026-12-20T11:00:00Z",
            place_id: "p1",
            lat: 15.5,
            lng: 73.8,
            cost: "800.00",
            currency: "INR",
            source: "simulated",
            details: { title: "Fort Aguada", rating: 4.7 },
            status: "proposed",
          },
        ]}
        activeDay={0}
        onSelectDay={vi.fn()}
        selectedItemId={null}
        onSelectItem={vi.fn()}
      />
    );
    expect(itinHtml).toContain("Fort Aguada");
    expect(itinHtml).toContain("★ 4.7");
    expect(itinHtml).toContain("₹800");
    expect(itinHtml).not.toMatch(ISO_TS_RE);
  });
});
