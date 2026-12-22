import { describe, expect, it } from "vitest";
import { rememberUsers, userLabel } from "./userLabel";

describe("userLabel", () => {
  it("shows the role name instead of the login id", () => {
    rememberUsers([{ id: "demo-gm-sales", name: "GM Sales", role: "GM Sales", can_approve: true }]);
    expect(userLabel("demo-gm-sales")).toBe("GM Sales");
    expect(userLabel("demo-sales-manager")).toBe("Sales manager");
    expect(userLabel("demo-admin")).toBe("Admin");
    expect(userLabel("U015")).toBe("U015");
    expect(userLabel(null)).toBe("");
  });
});
