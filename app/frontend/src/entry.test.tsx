import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { NotificationBell, ago, takeOpenRef } from "./components/Notifications";
import { AssistantBubble, Landing, SignIn, ThemeToggle } from "./components/Entry";
import { NAV } from "./nav";
import { presentText, renameUc } from "./present";
import { plainNames } from "./components/GoldBoards";

afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("entry screens", () => {
  it("landing page leads to sign-in and never shows a made-up figure", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    const onSignIn = vi.fn();
    render(<Landing onSignIn={onSignIn} />);
    expect(screen.getByText(/Next Dimension/)).toBeTruthy();
    expect(screen.getAllByText("—").length).toBe(4); // figures wait for the gold views
    fireEvent.click(screen.getByText(/Sign in to the platform/));
    expect(onSignIn).toHaveBeenCalled();
  });

  it("sign-in sends the username and password and reports a refusal", async () => {
    const fetchMock = vi.fn(async () => new Response(JSON.stringify({ detail: "The username or password is not correct." }), { status: 401 }));
    vi.stubGlobal("fetch", fetchMock);
    const onSignedIn = vi.fn();
    render(<SignIn onSignedIn={onSignedIn} onBack={() => undefined} />);
    fireEvent.change(screen.getByLabelText("Username"), { target: { value: "admin" } });
    fireEvent.change(screen.getByLabelText("Password", { selector: "input" }), { target: { value: "wrong" } });
    fireEvent.click(screen.getByText("Sign in →"));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(onSignedIn).not.toHaveBeenCalled();
    const sent = JSON.parse((fetchMock.mock.calls[0] as unknown as [string, RequestInit])[1].body as string);
    expect(sent).toEqual({ username: "admin", password: "wrong" });

    fetchMock.mockImplementationOnce(async () => new Response(JSON.stringify({ id: "platform-admin", name: "Platform admin", role: "Platform admin", can_approve: true })));
    fireEvent.click(screen.getByText("Sign in →"));
    await waitFor(() => expect(onSignedIn).toHaveBeenCalledWith(expect.objectContaining({ id: "platform-admin" })));
  });

  it("the bell counts unread notifications and opens the review page", async () => {
    const rows = [{ id: 7, created_at: new Date().toISOString(), kind: "reply_review", ref: "PRQ00282", title: "Reply to PRQ00282 is waiting for your review",
      body: "Missing 3 field(s).", link: "uc4-triage", from_name: "Estimator", from_role: "Estimator", read_at: null }];
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify({ unread: 1, rows }))));
    render(<NotificationBell userId="u1" />);
    const bell = await screen.findByLabelText("Notifications, 1 unread");
    fireEvent.click(bell);
    fireEvent.click(screen.getByText("Reply to PRQ00282 is waiting for your review"));
    expect(window.location.hash).toBe("#uc4-triage");
    expect(takeOpenRef("uc4-triage")).toBe("PRQ00282");
    expect(takeOpenRef("uc4-triage")).toBeNull();
    expect(ago(new Date(Date.now() - 5 * 60000).toISOString())).toBe("5 min ago");
  });

  it("theme switch labels the theme it switches to", () => {
    const toggle = vi.fn();
    render(<ThemeToggle theme="light" toggle={toggle} />);
    fireEvent.click(screen.getByLabelText("Switch to dark theme"));
    expect(toggle).toHaveBeenCalled();
  });

  it("the floating assistant opens a chat panel and closes it", () => {
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => undefined)));
    render(<AssistantBubble />);
    fireEvent.click(screen.getByLabelText("Open the ERP assistant"));
    expect(screen.getByRole("dialog", { name: "ERP assistant" })).toBeTruthy();
    fireEvent.click(screen.getByLabelText("Close the assistant"));
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("no use-case codes in the menu or in presented text", () => {
    const titles = JSON.stringify(NAV);
    expect(titles).not.toMatch(/"title":"UC\d/);
    expect(presentText("UC1A Take-off feeds UC2 and UC3")).toBe("Drawing take-off feeds Floor schedules and Costing");
    expect(renameUc("UC1A take-off from DXF drawings")).toBe("Drawing take-off from DXF drawings");
    const b = plainNames({ key: "D1", title: "", summary: "", views: [], queried_at: "", tiles: [],
      charts: [{ id: "x", title: "", description: "", kind: "bars", fmt: "int", labels: ["1A Sensor layout", "3 Costing and quotation"], series: [] }],
      table: { title: "", description: "", columns: [], rows: [["1B Air outlet selection", 16]] } });
    expect(b.charts[0].labels).toEqual(["Sensor layout", "Costing and quotation"]);
    expect(b.table.rows[0][0]).toBe("Air outlet selection");
  });
});
