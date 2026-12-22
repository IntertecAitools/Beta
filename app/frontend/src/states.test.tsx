// Component tests for the request states, the not-built behaviour and the verify-queue bulk rule.
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ReactNode } from "react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Feature, FeatureStatus } from "./api";
import { SUBMITTAL_DISCLAIMER, Disclaimer } from "./components/Disclaimer";
import { AppContext, Resource, ResourceState, useResource } from "./features";
import { FeatureButton } from "./pages/common";
import { VerifyQueue } from "./pages/VerifyQueue";

afterEach(() => { cleanup(); vi.unstubAllGlobals(); localStorage.clear(); });

function withFeatures(flags: Record<string, FeatureStatus>, ui: ReactNode) {
  const features: Record<string, Feature> = Object.fromEntries(Object.entries(flags).map(([id, status]) =>
    [id, { feature_id: id, name: id, status, validated_on: "", note: "" }]));
  return <AppContext.Provider value={{ features, user: null, meta: null }}>{ui}</AppContext.Provider>;
}

function respond(status: number, body: unknown) {
  return vi.fn(async () => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } }));
}

describe("Resource states", () => {
  const cases: [ResourceState<string[]>, string][] = [
    [{ status: "loading" }, "Loading rows..."],
    [{ status: "notbuilt", message: "Not built yet: X (X)." }, "Not built yet."],
    [{ status: "error", message: "boom", code: 500 }, "Could not load rows: boom"],
    [{ status: "empty", data: [] }, "Nothing here."],
    [{ status: "ok", data: ["a", "b"] }, "a,b"],
  ];
  it.each(cases)("renders %o", (state, text) => {
    render(<Resource state={state} what="rows" empty="Nothing here.">{(d) => <span>{d.join(",")}</span>}</Resource>);
    expect(screen.getByText(text, { exact: false })).toBeTruthy();
  });
});

describe("useResource", () => {
  function Probe({ path }: { path: string }) {
    const { state } = useResource<unknown[]>(path);
    return <Resource state={state} what="things" empty="none">{() => <span>data</span>}</Resource>;
  }
  it("shows the not-built state when the backend answers 501", async () => {
    vi.stubGlobal("fetch", respond(501, { detail: "Not built yet: UC2 HVAC outlet schedule (UC2-HVAC)." }));
    render(<Probe path="/api/uc2/hvac-schedule" />);
    await waitFor(() => expect(screen.getByText(/The backend answered 501/)).toBeTruthy());
    expect(screen.queryByText("data")).toBeNull();
  });
  it("shows the API's message on any other error", async () => {
    vi.stubGlobal("fetch", respond(403, { detail: "You are not allowed." }));
    render(<Probe path="/api/x" />);
    await waitFor(() => expect(screen.getByText("Could not load things: You are not allowed.")).toBeTruthy());
  });
  it("shows the empty state for an empty list", async () => {
    vi.stubGlobal("fetch", respond(200, []));
    render(<Probe path="/api/x" />);
    await waitFor(() => expect(screen.getByText("none")).toBeTruthy());
  });
  it("sends the demo user", async () => {
    localStorage.setItem("beta-demo-user", "demo-estimator");
    const f = respond(200, [1]);
    vi.stubGlobal("fetch", f);
    render(<Probe path="/api/x" />);
    await waitFor(() => expect(screen.getByText("data")).toBeTruthy());
    const headers = (f.mock.calls[0] as unknown as [string, RequestInit])[1].headers as Headers;
    expect(headers.get("X-Demo-User")).toBe("demo-estimator");
  });
});

describe("FeatureButton", () => {
  it("is disabled while the feature is NOT-BUILT and says why", () => {
    render(withFeatures({ F: "NOT-BUILT" }, <FeatureButton feature="F">Go</FeatureButton>));
    const b = screen.getByText("Go") as HTMLButtonElement;
    expect(b.disabled).toBe(true);
    expect(b.title).toBe("Not built yet (F)");
  });
  it("is enabled once the CSV flag says BUILT, with no UI change", () => {
    render(withFeatures({ F: "BUILT" }, <FeatureButton feature="F">Go</FeatureButton>));
    expect((screen.getByText("Go") as HTMLButtonElement).disabled).toBe(false);
  });
  it("stays disabled when the feature row has not loaded", () => {
    render(withFeatures({}, <FeatureButton feature="F">Go</FeatureButton>));
    expect((screen.getByText("Go") as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("Verify queue (contract test for when VERIFY-QUEUE is built)", () => {
  const queue = {
    threshold: 0.9,
    items: [
      { id: "a", source: "PDF", document: "d.pdf", page: 1, field: "Airflow", value: "150", confidence: 0.95, status: "Unconfirmed", by: null, at: null },
      { id: "b", source: "OCR", document: "d.pdf", page: 2, field: "Size", value: "600x200", confidence: 0.6, status: "Unconfirmed", by: null, at: null },
    ],
  };
  it("allows bulk confirm only when every chosen item is at or above the threshold", async () => {
    vi.stubGlobal("fetch", respond(200, queue));
    render(withFeatures({ "VERIFY-QUEUE": "BUILT" }, <VerifyQueue />));
    await waitFor(() => expect(screen.getByText(/Bulk-confirm threshold: 90%/)).toBeTruthy());
    const bulk = () => screen.getByText(/^Confirm \d* ?chosen$/) as HTMLButtonElement;
    expect(bulk().disabled).toBe(true);                              // nothing chosen
    await act(async () => { fireEvent.click(screen.getByLabelText("Choose Airflow")); });
    expect(bulk().disabled).toBe(false);                             // 95% >= 90%
    await act(async () => { fireEvent.click(screen.getByLabelText("Choose Size")); });
    expect(bulk().disabled).toBe(true);                              // 60% < 90%
    expect(screen.getByText(/1 chosen item\(s\) below the 90% threshold/)).toBeTruthy();
    expect(screen.getAllByText(/Extracted from (PDF|OCR): verify/).length).toBeGreaterThanOrEqual(2);
  });
  it("shows the not-built state and disables every action while NOT-BUILT", async () => {
    vi.stubGlobal("fetch", respond(501, { detail: "Not built yet: verify queue (VERIFY-QUEUE)." }));
    render(withFeatures({ "VERIFY-QUEUE": "NOT-BUILT" }, <VerifyQueue />));
    await waitFor(() => expect(screen.getByText(/The backend answered 501/)).toBeTruthy());
    expect((screen.getByText(/^Confirm \d* ?chosen$/) as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("Labels", () => {
  it("UC1B disclaimer has the exact wording", () => {
    render(<Disclaimer />);
    expect(screen.getByText("Not Beta-certified: verify against Beta's Selection Software before any customer submittal.")).toBeTruthy();
    expect(SUBMITTAL_DISCLAIMER.startsWith("Not Beta-certified:")).toBe(true);
  });
});
