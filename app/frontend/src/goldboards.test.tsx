import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { Board, type BoardData, fmtValue } from "./components/GoldBoards";

afterEach(cleanup);

const BOARD: BoardData = {
  key: "D5", title: "Receivables, stock and ERP assistant", summary: "Open receivables by age.", views: ["ar_ageing", "stock_cover"],
  queried_at: "2026-12-18T16:00:00Z",
  tiles: [
    { label: "Open receivables", fmt: "aed", footnote: "All ageing buckets", icon: "coins", value: 3421909.32 },
    { label: "Over 90 days", fmt: "aed", footnote: "Chase first", icon: "alert", value: 88650.12 },
    { label: "Win rate", fmt: "pct", footnote: "Won ÷ sent", icon: "percent", value: 0.2784 },
  ],
  charts: [
    { id: "ageing", title: "Receivables by age", description: "AED", kind: "columns", fmt: "aed", labels: ["0 Not due", "1-30", "90+"], series: [{ label: "Open", values: [2357344.4, 653482.25, 88650.12] }] },
    { id: "customers", title: "Largest open balances", description: "Top 8", kind: "bars", fmt: "aed", labels: ["Amber Creek MEP Contracting LLC", "Copper Lagoon"], series: [{ label: "Open", values: [281194.78, 268500] }] },
    { id: "trend", title: "Quoted and won per month", description: "AED", kind: "line", fmt: "aed", labels: ["2025-01-01", "2025-02-01", "2025-03-01"],
      series: [{ label: "Value quoted", values: [1956429.08, 2100000, 1800000] }, { label: "Value won", values: [361840, 400000, 300000] }] },
  ],
  table: { title: "Overdue receivables", description: "Largest first", columns: [{ label: "Name", fmt: "text" }, { label: "Open AED", fmt: "aed" }], rows: [["Amber Creek MEP Contracting LLC", 281194.78]] },
};

describe("gold dashboards", () => {
  it("formats each kind of figure", () => {
    expect(fmtValue(3421909.32, "aed")).toBe("AED 3.4M");
    expect(fmtValue(88650.12, "aed")).toBe("AED 88.7K");
    expect(fmtValue(281194.78, "aed", true)).toBe("281,195");
    expect(fmtValue(0.2784, "pct")).toBe("28%");
    expect(fmtValue(0.975, "pct")).toBe("98%");
    expect(fmtValue(1.4347, "num1")).toBe("1.4");
    expect(fmtValue(768.07, "hours")).toBe("768.1 h");
    expect(fmtValue(151.8, "sec")).toBe("2.5 min");
    expect(fmtValue(null, "int")).toBe("—");
  });

  it("shows the tiles, every chart and the detail table", () => {
    render(<Board data={BOARD} />);
    expect(screen.getByText("AED 3.4M")).toBeTruthy();
    expect(screen.getByText("AED 88.7K")).toBeTruthy();
    expect(screen.getByText("28%")).toBeTruthy();
    for (const t of ["Receivables by age", "Largest open balances", "Quoted and won per month", "Overdue receivables"]) expect(screen.getByText(t)).toBeTruthy();
    expect(screen.getByRole("img", { name: /Receivables by age/ })).toBeTruthy();
    expect(screen.getByRole("img", { name: /Quoted and won per month/ })).toBeTruthy();
    expect(screen.getAllByText("Amber Creek MEP Contracting LLC").length).toBe(2);
    expect(screen.getByText("281,195")).toBeTruthy();
  });

  it("names both series of a two-line chart in a legend", () => {
    render(<Board data={BOARD} />);
    const legend = screen.getByRole("list", { name: /Quoted and won per month legend/ });
    expect(legend.textContent).toContain("Value quoted");
    expect(legend.textContent).toContain("Value won");
  });

  it("every chart can be read as a table", () => {
    render(<Board data={BOARD} />);
    fireEvent.click(screen.getAllByRole("button", { name: "Table" })[0]);
    const table = screen.getByRole("table", { name: "Receivables by age" });
    expect(table.textContent).toContain("0 Not due");
    expect(table.textContent).toContain("2,357,344");
  });

  it("says where the figures come from and when they were read", () => {
    render(<Board data={BOARD} />);
    expect(screen.getByText("beta_gold.ar_ageing")).toBeTruthy();
    expect(screen.getByText(/read on Trino/)).toBeTruthy();
  });
});
