// Part 2.2 (c): after approval the home summary counts the approved quotation and says it is the app's own
// summary, not dashboard D3.
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Meta } from "./api";
import { AppContext } from "./features";
import { Overview } from "./pages/Overview";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const META: Meta = { cert_classes: {}, known_limits: [], demo_mode: true, preparer_roles: ["Estimator"],
  pricing_role: "Sales manager", demo_admin_role: "Administrator" };

describe("Home summary after approval", () => {
  it("shows the approved quotation, labelled as the app's own summary", async () => {
    const approved = { id: "q1", quote_no: "Q-BI-0001", version: 1, status: "Approved", created_at: "2026-12-18T00:00:00+00:00",
      label: "canonical", submitted_total: "348423.53", approved_at: "2026-12-18T01:00:00+00:00" };
    vi.stubGlobal("fetch", vi.fn(async (_url: string, _init?: RequestInit) =>
      new Response(JSON.stringify([approved]), { status: 200, headers: { "Content-Type": "application/json" } })));
    render(
      <AppContext.Provider value={{ features: {}, user: null, meta: META }}>
        <Overview steps={[]} project={null} meta={META} go={() => {}} />
      </AppContext.Provider>);
    await waitFor(() => expect(screen.getByText("AED 348,423.53")).toBeTruthy());
    expect(screen.getByText("Latest submitted: Q-BI-0001 v1 (Approved)")).toBeTruthy();
    const approvedStat = screen.getByText("Approved", { selector: ".stats span" });
    expect(approvedStat.previousElementSibling?.textContent).toBe("1");
    expect(screen.getByText("This is the app's own summary of its quotations, not dashboard D3.")).toBeTruthy();
  });
});
