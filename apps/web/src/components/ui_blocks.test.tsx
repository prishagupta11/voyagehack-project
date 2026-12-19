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
    const simHtml = renderToStaticMarkup(
      <OptionCard
        id="flt-1"
        kind="flights"
        title="IndiGo 6E-2041 DEL -> GOI"
        subtitle="IndiGo"
        price="5400.00"
        currency="INR"
        times="08:00 – 10:35"
        duration_minutes={155}
        stops={0}
        rating={4.5}
        availability="available"
        is_live={false}
        source="simulated"
        updated_minutes_ago={5}
      />
    );
    expect(simHtml).toContain("IndiGo 6E-2041");
    expect(simHtml).toContain("₹5,400");
    expect(simHtml).toContain("2h 35m");
    expect(simHtml).toContain("Non-stop");
    expect(simHtml).toContain("Updated 5 min ago");
    expect(simHtml).toContain("Simulated");
    expect(simHtml).not.toContain(">Book<");
    expect(simHtml).not.toMatch(ISO_TS_RE);
    expect(simHtml).not.toContain('{"');

    const liveHtml = renderToStaticMarkup(
      <OptionCard
        id="flt-live"
        kind="flights"
        title="Air India AI-101"
        price="6200.00"
        currency="INR"
        is_live={true}
        source="live"
        action_label="Book"
        action_url="https://example.com/book"
      />
    );
    expect(liveHtml).toContain("Live");
    expect(liveHtml).toContain('rel="noopener noreferrer"');
    expect(liveHtml).toContain(">Book</a>");

    const redirectHtml = renderToStaticMarkup(
      <OptionCard
        id="red-1"
        kind="flights"
        title="Check price on Google Flights"
        is_live={true}
        is_redirect={true}
        source="external"
        action_label="Check price on Google Flights"
        action_url="https://www.google.com/travel/flights?q=Flights+to+Goa"
      />
    );
    expect(redirectHtml).toContain("Check price on Google Flights");
    expect(redirectHtml).not.toContain("₹");
    expect(redirectHtml).toContain('rel="noopener noreferrer"');

    const listingHtml = renderToStaticMarkup(
      <OptionCard
        id="p1"
        kind="hotels"
        offer_kind="listing"
        title="Taj Fort Aguada"
        price={null}
        rating={4.8}
        is_live={true}
        source="google"
        action_label="View on provider"
        action_url="https://tajhotels.com/goa"
      />
    );
    expect(listingHtml).toContain("Price on provider");
    expect(listingHtml).toContain("View on provider");

    const testDataHtml = renderToStaticMarkup(
      <OptionCard
        id="am-1"
        kind="flights"
        title="AI 887 DEL -> BOM"
        price="5420.00"
        currency="INR"
        is_live={false}
        is_test_data={true}
        source="test_data"
      />
    );
    expect(testDataHtml).toContain("Test data");
    expect(testDataHtml).not.toContain("Live");
    expect(testDataHtml).not.toContain(">Book<");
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
