import { describe, expect, it } from "vitest";
import { formatMicros } from "../domain/currency";

describe("formatMicros", () => {
  it("keeps null as unknown and never coerces to zero", () => {
    expect(formatMicros(null, "CNY", "费用未知")).toBe("费用未知");
    expect(formatMicros(null, null, "预算未设定")).toBe("预算未设定");
  });

  it("formats zero explicitly as zero", () => {
    expect(formatMicros(0, "CNY", "费用未知")).toBe("¥0.00");
    expect(formatMicros(0, "USD", "费用未知")).toBe("$0.00");
  });

  it("formats micro-units cleanly with explicit currency", () => {
    expect(formatMicros(1_000_000, "CNY", "预算未设定")).toBe("¥1.00");
    expect(formatMicros(120_000, "CNY", "费用未知")).toBe("¥0.12");
    expect(formatMicros(125_500, "CNY", "费用未知")).toBe("¥0.1255");
    expect(formatMicros(2_500_000, "EUR", "费用未知")).toBe("€2.50");
    expect(formatMicros(1_000_000, "JPY", "费用未知")).toBe("JPY 1.00");
  });

  it("never guesses currency symbol when currency is null or empty", () => {
    expect(formatMicros(0, null, "费用未知")).toBe("0.00（币种未指定）");
    expect(formatMicros(500_000, null, "预算未设定")).toBe(
      "0.50（币种未指定）"
    );
    expect(formatMicros(500_000, "  ", "预算未设定")).toBe(
      "0.50（币种未指定）"
    );
  });
});
