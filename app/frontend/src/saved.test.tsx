import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useSaved } from "./saved";

afterEach(() => { cleanup(); localStorage.clear(); });

function Box() {
  const [v, setV] = useSaved("test-margin", 15);
  return <button onClick={() => setV(22)}>margin {v}</button>;
}

describe("work in progress survives a page refresh", () => {
  it("keeps a changed value after the page is drawn again", () => {
    render(<Box />);
    act(() => screen.getByRole("button").click());
    expect(screen.getByRole("button").textContent).toBe("margin 22");
    cleanup();                       // the refresh: the page is gone and drawn again
    render(<Box />);
    expect(screen.getByRole("button").textContent).toBe("margin 22");
  });
});
