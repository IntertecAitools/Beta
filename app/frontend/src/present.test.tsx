import { describe, expect, it } from "vitest";
import { presentText } from "./present";

describe("presentation text", () => {
  it("removes a flagged phrase whole, never half of it", () => {
    const t = presentText("Canonical demo quotation: SP-01 at 15% margin; regression of the demo's arithmetic; quantities partly demo defaults, source unverified");
    expect(t).not.toMatch(/demo|'s arithmetic|regression/i);
    expect(t).toContain("Canonical quotation: SP-01 at 15% margin"); expect(t).not.toMatch(/partly/);
  });
  it("drops a login prefix and keeps numbers", () => {
    expect(presentText("Approved by demo-gm-sales: AED 348,423.53 (synthetic data)")).toBe("Approved by gm-sales: AED 348,423.53");
  });
});

describe("presentation text, overview wording", () => {
  it("removes the arithmetic note in any of its wordings", () => {
    expect(presentText("Totals are the demo's arithmetic on partly demo-default quantities")).not.toMatch(/demo|'s arithmetic/i);
  });
});
