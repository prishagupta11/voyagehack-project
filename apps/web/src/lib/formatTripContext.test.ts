import { describe, expect, it } from "vitest";
import { formatInr, formatTravellers, formatTripContext, formatTripDate } from "./formatTripContext";

describe("formatTripContext", () => {
  it("formats dates, INR currency, and traveller counts without raw ISO strings", () => {
    const formatted = formatTripContext({
      origin: "Delhi",
      destination: "Manali",
      start_date: "2026-12-20",
      end_date: "2026-12-24",
      travellers: { adults: 2, children: 1 },
      budget: { amount: 25000, currency: "INR", level: "mid" },
      pace: "balanced",
      interests: ["mountains"],
    });

    expect(formatted.route).toBe("Delhi → Manali");
    expect(formatted.dates).not.toContain("2026-12-20");
    expect(formatted.dates).toContain("Dec 2026");
    expect(formatted.travellers).toBe("2 adults, 1 child");
    expect(formatted.budget).toContain("₹25,000");
    expect(formatted.budget).toContain("Mid");
    expect(formatted.preferences).toContain("balanced pace");
  });

  it("handles singular and empty cases", () => {
    expect(formatTravellers({ adults: 1, children: 0 })).toBe("1 adult");
    expect(formatInr(1500, "INR")).toBe("₹1,500");
    expect(formatTripDate("2026-12-20")).not.toContain("2026-12-20");
  });
});
