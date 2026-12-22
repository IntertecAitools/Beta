// UC5 chat: an answer renders its citations as chips, its sources with the query and rows, and the figures check.
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Feature, Meta } from "./api";
import { AppContext } from "./features";
import { Uc5Chat } from "./pages/Uc5Chat";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); });

const META: Meta = { cert_classes: {}, known_limits: [], demo_mode: true, preparer_roles: ["Estimator"],
  pricing_role: "Sales manager", demo_admin_role: "Administrator" };
const FEATURES: Record<string, Feature> = { "UC5-FREE-TEXT": { feature_id: "UC5-FREE-TEXT", name: "", status: "BUILT-UNVALIDATED", validated_on: "", note: "" } };
const json = (d: unknown) => new Response(JSON.stringify(d), { status: 200, headers: { "Content-Type": "application/json" } });
const REPLY = {
  id: 1, answer: "Two invoices are over 90 days overdue, **AED 88,650.12** in total [S1].\n\n| Customer | Amount |\n|---|---|\n| C0030 | 74,565.50 |",
  cited: ["S1"], model: "us.anthropic.claude-sonnet-5", ms: 9100, failed: false, checked: { figures: 3, unsupported: [] },
  steps: [{ tool: "run_approved_question", input: { question_id: "QB06" }, outcome: "ok", detail: null }],
  sources: [{ id: "S1", kind: "data", title: "QB06: Which invoices are more than 90 days overdue?", engine: "PRISM (Trino)",
    sql: "SELECT i.invoice_id FROM iceberg.beta_silver.erp_invoice i", tables: ["erp_invoice"], filters: [],
    columns: ["invoice_id", "amount_aed"], rows: [["INV000132", 74565.5]], row_count: 1 }],
};

describe("UC5 chat", () => {
  it("shows the answer with citation chips, the source and the figures check", async () => {
    const fetch = vi.fn(async (url: string, _init?: RequestInit) => {
      if (url.includes("/api/uc5/chat/status")) return json({ configured: true, model: "us.anthropic.claude-sonnet-5", region: "us-east-1", documents: 4, passages: 87, tables: 32, views: 10 });
      if (url.includes("/api/uc5/bank")) return json({ users: [{ user_id: "U015", role: "Finance", display_name: "Finance user 1", can_see_margin: "True", can_see_all_customers: "True" }] });
      if (url.includes("/api/uc5/chat")) return json(REPLY);
      return new Response("{}", { status: 404 });
    });
    vi.stubGlobal("fetch", fetch);
    render(<AppContext.Provider value={{ features: FEATURES, user: null, meta: META }}><Uc5Chat /></AppContext.Provider>);
    await waitFor(() => expect(screen.getByText(/Claude on Amazon Bedrock/)).toBeTruthy());
    fireEvent.click(screen.getByText(/Which invoices are more than 90 days overdue/));
    await waitFor(() => expect(screen.getByText("AED 88,650.12")).toBeTruthy());
    expect(screen.getAllByRole("button", { name: "S1" }).length).toBeGreaterThan(0);
    expect(screen.getByText(/3 figures found in the cited sources/)).toBeTruthy();
    expect(screen.getByText(/SELECT i.invoice_id FROM iceberg.beta_silver.erp_invoice i/)).toBeTruthy();
    const body = JSON.parse(fetch.mock.calls.find((c) => String(c[0]).endsWith("/api/uc5/chat"))![1]!.body as string);
    expect(body).toMatchObject({ ast_user_id: "U015", history: [] });
  });
});
