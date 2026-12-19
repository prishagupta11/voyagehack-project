import { describe, expect, it } from "vitest";
import { TOKENS } from "./tokens";

function relativeLuminance(hex: string): number {
  const clean = hex.replace("#", "");
  const [r, g, b] = [0, 2, 4].map((i) => {
    const c = parseInt(clean.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrastRatio(fg: string, bg: string): number {
  const l1 = relativeLuminance(fg);
  const l2 = relativeLuminance(bg);
  const [hi, lo] = l1 > l2 ? [l1, l2] : [l2, l1];
  return (hi + 0.05) / (lo + 0.05);
}

describe("Design tokens", () => {
  it("meets WCAG AA (>= 4.5:1) contrast for all text/background pairs", () => {
    const c = TOKENS.colors;
    const pairs: Array<[string, string, string]> = [
      ["ink on panel", c.ink, c.panel],
      ["ink on surface", c.ink, c.surface],
      ["muted on panel", c.muted, c.panel],
      ["muted on surface", c.muted, c.surface],
      ["on-accent on accent", c["on-accent"], c.accent],
      ["accent on panel", c.accent, c.panel],
      ["accent-ink on accent-soft", c["accent-ink"], c["accent-soft"]],
      ["ok on ok-soft", c.ok, c["ok-soft"]],
      ["warn on warn-soft", c.warn, c["warn-soft"]],
      ["err on err-soft", c.err, c["err-soft"]],
    ];
    for (const [label, fg, bg] of pairs) {
      expect(contrastRatio(fg, bg), label).toBeGreaterThanOrEqual(4.5);
    }
  });

  it("has no hard-coded hex colors outside tokens.ts", () => {
    const rawFiles = import.meta.glob("./**/*.{ts,tsx}", {
      query: "?raw",
      import: "default",
      eager: true,
    }) as Record<string, string>;
    const offenders: string[] = [];
    for (const [file, text] of Object.entries(rawFiles)) {
      if (file.endsWith("tokens.ts") || file.endsWith("tokens.test.ts")) continue;
      const matches = text.match(/#[0-9a-fA-F]{3,8}\b/g);
      if (matches) offenders.push(`${file}: ${matches.join(", ")}`);
    }
    expect(offenders).toEqual([]);
  });
});
