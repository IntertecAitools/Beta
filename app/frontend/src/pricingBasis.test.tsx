import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { afterEach, describe, expect, it } from "vitest";
import { Basis, basisBody, basisFromInputs, DEFAULT_BASIS, PricingBasis } from "./components/PricingBasis";

function Harness({ onBasis }: { onBasis: (b: Basis) => void }) {
  const [b, setB] = useState<Basis>(DEFAULT_BASIS);
  return <PricingBasis value={b} onChange={(x) => { setB(x); onBasis(x); }} />;
}

describe("Margin and markup", () => {
  afterEach(cleanup);
  it("keeps two separate values, each with a slider and a number box", () => {
    let last: Basis = DEFAULT_BASIS;
    render(<Harness onBasis={(b) => { last = b; }} />);
    fireEvent.change(screen.getByLabelText("margin percent"), { target: { value: "22.5" } });
    fireEvent.change(screen.getByLabelText("markup slider"), { target: { value: "35" } });
    expect(last).toEqual({ mode: "markup", margin: 22.5, markup: 35 });     // the value changed last prices
    fireEvent.change(screen.getByLabelText("margin slider"), { target: { value: "20" } });
    expect(last).toEqual({ mode: "margin", margin: 20, markup: 35 });
    expect(screen.queryByRole("radio")).toBeNull();                          // no Margin/Markup switch
  });

  it("clamps typed values and round-trips through the saved inputs", () => {
    let last: Basis = DEFAULT_BASIS;
    render(<Harness onBasis={(b) => { last = b; }} />);
    fireEvent.change(screen.getByLabelText("margin percent"), { target: { value: "150" } });
    expect(last.margin).toBe(95);
    const body = basisBody({ mode: "markup", margin: 18, markup: 42.5 });
    expect(body).toEqual({ pricing_basis: "markup", margin_pct: "0.18", markup_pct: "0.425" });
    expect(basisFromInputs(body)).toEqual({ mode: "markup", margin: 18, markup: 42.5 });
  });
});
