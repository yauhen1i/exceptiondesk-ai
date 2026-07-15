import { describe, expect, it } from "vitest";

import { money, titleCase } from "./format";

describe("formatting helpers", () => {
  it("formats procurement amounts with the supplied currency", () => {
    expect(money(12400, "EUR")).toContain("12,400.00");
  });

  it("formats machine statuses for the interface", () => {
    expect(titleCase("analysis_completed")).toBe("Analysis Completed");
  });
});
