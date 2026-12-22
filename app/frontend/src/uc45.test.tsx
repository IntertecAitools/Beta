// UC4 / UC5 screens: labels stay on screen; a refusal names its rule; the home cards use "simulated portal" and
// "approved question bank" wording with the status read from feature_status.csv.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import type { ReactElement } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Feature, Meta } from "./api";
import { AppContext } from "./features";
import { Overview } from "./pages/Overview";
import { Uc4Metrics, Uc4Triage } from "./pages/Uc4";
import { Uc5Ask, Uc5History } from "./pages/Uc5";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const META: Meta = { cert_classes: {}, known_limits: [], demo_mode: true, preparer_roles: ["Estimator"],
  pricing_role: "Sales manager", demo_admin_role: "Administrator" };
const F = (id: string, status: Feature["status"]): Feature => ({ feature_id: id, name: id, status, validated_on: "", note: "" });
const FEATURES = Object.fromEntries([F("UC4-TRIAGE", "BUILT-UNVALIDATED"), F("UC4-ATTACHMENTS", "NOT-BUILT"), F("UC4-METRICS", "BUILT-UNVALIDATED"),
  F("UC5-ASSISTANT", "BUILT-UNVALIDATED"), F("UC5-BENCHMARK", "BUILT-UNVALIDATED"), F("UC5-HISTORY", "BUILT-UNVALIDATED"),
  F("UC5-FREE-TEXT", "NOT-BUILT")].map((f) => [f.feature_id, f]));

const json = (d: unknown) => new Response(JSON.stringify(d), { status: 200, headers: { "Content-Type": "application/json" } });
function serve(routes: Record<string, unknown>) {
  vi.stubGlobal("fetch", vi.fn(async (url: string) => {
    const key = Object.keys(routes).sort((a, b) => b.length - a.length).find((k) => url.includes(k));
    return key ? json(routes[key]) : new Response("{}", { status: 404 });
  }));
}
const wrap = (el: ReactElement) => render(<AppContext.Provider value={{ features: FEATURES, user: null, meta: META }}>{el}</AppContext.Provider>);

describe("UC4 screens", () => {
  it("triage keeps the synthetic and attachments labels", async () => {
    serve({ "/api/uc4/requests": { rows: [], total: 0, label: "", scopes: [], statuses: [] }, "/api/uc4/partners": { rows: [] },
      "/api/uc4/required-fields": { rows: [], required: {}, label: "", edited: false } });
    wrap(<Uc4Triage />);
    expect(screen.getByText(/Simulated portal: nothing is received from or sent to a partner/)).toBeTruthy();
    expect(screen.getByText(/not demonstrable: no attachment files in the dataset/)).toBeTruthy();
  });

  it("metrics say they are the app's own page, not dashboard D4", async () => {
    const b = { requests: 330, incomplete_on_arrival: 159, median_first_reply_hours: 21.05, mean_info_cycles: 0.6, median_days_to_quote: 7.1, days_to_quote_blank: 0 };
    serve({ "/api/uc4/metrics": { overall: { ...b, incomplete_share_pct: 48.2 }, by_scope: {}, by_month: [], info_cycles_distribution: {},
      most_missing_fields: [], label: "The app's own page from ptl_request (synthetic history), not dashboard D4",
      data_label: "Synthetic", brd_story: "BRD UC4" } });
    wrap(<Uc4Metrics />);
    await waitFor(() => expect(screen.getByText(/not dashboard D4/)).toBeTruthy());
    expect(screen.getByText("48.2%")).toBeTruthy();
  });
});

describe("UC5 screens", () => {
  const bank = { questions: [{ question_id: "QB08", primary_role: "Finance", question: "What is the margin on won lighting-control quotations this year?",
    main_table: "erp_quotation_header", logic: "", needs: "can_see_margin", customer_scoped: "no", rule_basis: "", derived: null, interpretations: [], chart: null }],
    as_of: "2026-11-30", label: "", bench_label: "", users: [{ user_id: "U001", role: "Sales", display_name: "Sales user 1", can_see_margin: "False", can_see_all_customers: "False" }],
    user_salesrep: [{ user_id: "U001", salesrep_id: "SR01", rule: "Demo rule" }] };

  it("a refused question names the rule", async () => {
    serve({ "/api/uc5/bank": bank, "/api/uc5/log": { refusals: [] },
      "/api/uc5/ask": { status: "refused", question_id: "QB08", message: "Refused before the query ran: can_see_margin is False for role Sales" } });
    wrap(<Uc5Ask />);
    await waitFor(() => expect(screen.getByText(/Ask as/)).toBeTruthy());
    expect(screen.getByText(/Approved question bank: 20 questions/)).toBeTruthy();
    fireEvent.change(screen.getByLabelText(/Bank question/), { target: { value: "QB08" } });
    fireEvent.click(screen.getByText("Ask"));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("can_see_margin is False for role Sales"));
  });

  it("an empty answer says no rows at this date, with the filters and why; a date-dependent answer shows 7 Dec beside it", async () => {
    serve({ "/api/uc5/bank": bank, "/api/uc5/log": { refusals: [] },
      "/api/uc5/ask": { status: "answered", question_id: "QB08", question: "q", columns: ["po_id"], rows: [], row_count: 0, sql: "SELECT", params: { today: "2026-11-30" },
        tables: ["erp_purchase_order"], filters: [], interpretations: [], derived: null, query_ms: 1, total_ms: 1, ask_id: 1, as_of: "2026-11-30",
        empty: { message: "No rows at this date (2026-11-30).", where: "p.status = 'In transit' AND p.eta_date < :today", params: { today: "2026-11-30" }, filters: [],
          reason: "Data: the earliest ETA of a purchase order still in transit is 2026-12-04, so none is late on 2026-11-30." },
        alt: { as_of: "2026-12-07", columns: ["po_id"], rows: [{ po_id: "PO00173" }], row_count: 1, params: {} },
        alt_note: "Differs on 2026-12-07 (dataset README; OQ-UC5-1)." } });
    wrap(<Uc5Ask />);
    await waitFor(() => expect(screen.getByText(/Ask as/)).toBeTruthy());
    fireEvent.change(screen.getByLabelText(/Bank question/), { target: { value: "QB08" } });
    fireEvent.click(screen.getByText("Ask"));
    await waitFor(() => expect(screen.getByText("No rows at this date (2026-11-30).")).toBeTruthy());
    expect(screen.getByText("p.status = 'In transit' AND p.eta_date < :today")).toBeTruthy();
    expect(screen.getByText(/Why: Data: the earliest ETA/)).toBeTruthy();
    expect(screen.getByText("As of 2026-12-07: a different answer.")).toBeTruthy();
    expect(screen.getByText("PO00173")).toBeTruthy();
  });

  it("history is labelled simulated, not measured accuracy", async () => {
    serve({ "/api/uc5/history": { label: "Simulated history (ast_query_log, scenario pov_simulated): generated usage, not measured accuracy or speed of this app",
      rows: 1150, first: "a", last: "b", scenarios: ["pov_simulated"], by_question: [], simulated_latency_ms: { median: 1, worst: 2 }, simulated_feedback: {} } });
    wrap(<Uc5History />);
    await waitFor(() => expect(screen.getByText(/not measured accuracy/)).toBeTruthy());
  });
});

describe("Home cards for UC4 and UC5", () => {
  it("use the simulated portal and approved question bank wording, with the CSV status", async () => {
    serve({ "/api/uc3/quotes": [] });
    wrap(<Overview steps={[]} project={null} meta={META} go={() => {}} />);
    expect(screen.getByText(/Simulated portal on synthetic partner requests/)).toBeTruthy();
    expect(screen.getByText(/Approved question bank on the synthetic ERP/)).toBeTruthy();
    expect(screen.queryByText(/ask anything/i)).toBeNull();
    expect(screen.getAllByText("Built, not validated").length).toBeGreaterThanOrEqual(2);
  });
});
