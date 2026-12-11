import { describe, expect, it } from "vitest";
import { buildPriceHistogram, snapToPriceStep } from "./price-histogram";

describe("buildPriceHistogram", () => {
  it("has no histogram without prices", () => {
    expect(buildPriceHistogram([])).toBeNull();
  });

  it("spreads every price over rounded bounds", () => {
    const histogram = buildPriceHistogram([420, 480, 610, 760, 990]);

    expect(histogram?.lowest).toBe(400);
    expect(histogram?.highest).toBe(1000);
    expect(histogram?.counts.reduce((total, count) => total + count, 0)).toBe(5);
  });

  it("leaves the most expensive outliers out of the range", () => {
    const costs = [...Array.from({ length: 40 }, (_, index) => 400 + index * 10), 9000];

    expect(buildPriceHistogram(costs)?.highest).toBeLessThan(9000);
  });

  it("snaps amounts to steps of fifty dollars", () => {
    expect(snapToPriceStep(912)).toBe(900);
    expect(snapToPriceStep(930)).toBe(950);
  });
});
