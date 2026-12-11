import { describe, expect, it } from "vitest";
import { describeSuggestion } from "./search-suggestions";

describe("describeSuggestion", () => {
  it("names the new budget and how many listings it adds", () => {
    expect(
      describeSuggestion({
        relaxation: "raise_max_cost",
        gained_count: 8,
        max_monthly_cost_usd: 950,
      }),
    ).toMatch(/^Subir a .*950 · \+8$/);
  });

  it("names the filter to drop", () => {
    expect(
      describeSuggestion({
        relaxation: "drop_min_bathrooms",
        gained_count: 3,
        max_monthly_cost_usd: null,
      }),
    ).toBe("Quitar el mínimo de baños · +3");
  });
});
