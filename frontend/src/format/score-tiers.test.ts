import { describe, expect, it } from "vitest";
import { countReaching, tierForMinScore } from "./score-tiers";

describe("score tiers", () => {
  it("places a saved minimum score in the strictest tier it reaches", () => {
    expect(tierForMinScore(85).value).toBe("best");
    expect(tierForMinScore(70).value).toBe("good");
    expect(tierForMinScore(30).value).toBe("all");
  });

  it("counts the scores that reach a minimum", () => {
    expect(countReaching([90, 75, 61, 40], 60)).toBe(3);
  });
});
