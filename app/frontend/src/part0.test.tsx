// Part 0 component tests: home statuses come from /api/features (not hard-coded), the currency note next to money,
// and "Reset demo data" only for the Administrator in demo mode.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Feature, FeatureStatus, Meta, User } from "./api";
import { AppContext } from "./features";
import { AdminDemoData } from "./pages/AdminDemoData";
import { Overview } from "./pages/Overview";
import { ERP_GROUP, NAV } from "./nav";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); localStorage.clear(); });

const META: Meta = { cert_classes: {}, known_limits: [], demo_mode: true, preparer_roles: ["Estimator", "Sales manager"],
  pricing_role: "Sales manager", demo_admin_role: "Administrator" };
const QUOTE = { id: "q1", quote_no: "Q-BI-0001", version: 1, status: "Pending approval", created_at: "2026-12-18T00:00:00+00:00",
  label: "canonical", submitted_total: "348423.53", approved_at: null };

function features(status: (id: string) => FeatureStatus): Record<string, Feature> {
  const ids = [...NAV, ERP_GROUP].flatMap((g) => g.items.flatMap((i) => i.features));
  return Object.fromEntries(ids.map((id) => [id, { feature_id: id, name: `name of ${id}`, status: status(id), validated_on: "", note: "" }]));
}

function respond(body: unknown, status = 200) {
  return vi.fn(async (_url: string, _init?: RequestInit) =>
    new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

function home(flags: Record<string, Feature>) {
  return render(
    <AppContext.Provider value={{ features: flags, user: null, meta: META }}>
      <Overview steps={[]} project={null} meta={META} go={() => {}} />
    </AppContext.Provider>);
}

describe("Home build status follows /api/features", () => {
  it("shows each card's flag and not-built count from the feature rows", async () => {
    vi.stubGlobal("fetch", respond([QUOTE]));
    home(features(() => "BUILT"));
    expect(screen.getAllByText("Built").length).toBe(6);                  // UC1A, UC1B, UC2, UC3, UC4, UC5 cards
    expect(screen.queryByText(/not built yet/)).toBeNull();
  });

  it("changes when the rows change (nothing is hard-coded)", async () => {
    vi.stubGlobal("fetch", respond([QUOTE]));
    home(features((id) => (id === "UC2-SCH" ? "NOT-BUILT" : id.startsWith("UC3") ? "BUILT-UNVALIDATED" : "BUILT")));
    const uc2 = NAV.find((g) => g.id === "uc2")!.items.flatMap((i) => i.features).length;
    expect(screen.getByText(`1 of ${uc2} features in this area not built yet`)).toBeTruthy();
    expect(screen.getByText("name of UC2-SCH")).toBeTruthy();
    expect(screen.getAllByText("Built, not validated").length).toBe(1);   // UC3 card's main feature
  });

  it("shows the money totals without the currency note", async () => {
    vi.stubGlobal("fetch", respond([QUOTE]));
    home(features(() => "BUILT"));
    await waitFor(() => expect(screen.getByText("AED 348,423.53")).toBeTruthy());
    expect(screen.queryByText(/currency is an open BRD question/)).toBeNull();
  });
});

describe("Reset demo data", () => {
  const user = (role: string): User => ({ id: `u-${role}`, name: role, role, can_approve: false });
  function page(u: User, meta = META) {
    return render(
      <AppContext.Provider value={{ features: {}, user: u, meta }}>
        <AdminDemoData />
      </AppContext.Provider>);
  }

  it("is disabled for any other role", () => {
    page(user("Estimator"));
    expect((screen.getByRole("button", { name: "Reset demo data" }) as HTMLButtonElement).disabled).toBe(true);
    expect(screen.getByText(/Only the Administrator demo user can reset demo data/)).toBeTruthy();
  });

  it("is disabled outside demo mode", () => {
    page(user("Administrator"), { ...META, demo_mode: false });
    expect((screen.getByRole("button", { name: "Reset demo data" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("asks for confirmation, then posts and reports what was removed", async () => {
    const f = respond({ removed: { quotation: 2, upload_batch: 1 }, quotations: 1, seeded: "Q-BI-0001" });
    vi.stubGlobal("fetch", f);
    page(user("Administrator"));
    fireEvent.click(screen.getByRole("button", { name: "Reset demo data" }));
    expect(f).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Yes, reset" }));
    await waitFor(() => expect(screen.getByText(/Quotations now: 1 \(Q-BI-0001, canonical\)/)).toBeTruthy());
    expect(f.mock.calls[0][0]).toBe("/api/admin/reset-demo");
  });
});

import { renameBrand } from "./present";
describe("Beta naming", () => {
  it("rewords dataset paths and the old platform name", () => {
    expect(renameBrand("docs/beta/Beta_PRISM_Demo_Dataset_1/data/x.csv")).toBe("Beta dataset/data/x.csv");
    expect(renameBrand("Answered from PRISM IDP")).toBe("Answered from data platform");
    expect(renameBrand("prism_gold_views.sql")).toBe("prism_gold_views.sql");
  });
});
