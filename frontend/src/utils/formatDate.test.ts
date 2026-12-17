import { describe, expect, it } from "vitest";
import { formatDate } from "./formatDate";

describe("formatDate", () => {
  it("reformats an ISO date to DD-MM-YYYY", () => {
    expect(formatDate("2026-01-01")).toBe("01-01-2026");
  });

  it("handles the last day of the year", () => {
    expect(formatDate("2026-12-31")).toBe("31-12-2026");
  });
});
