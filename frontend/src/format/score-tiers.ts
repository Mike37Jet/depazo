export type ScoreTierValue = "best" | "good" | "all";

export interface ScoreTier {
  value: ScoreTierValue;
  label: string;
  minScore: number;
}

export const SCORE_TIERS: readonly ScoreTier[] = [
  { value: "best", label: "Mejores", minScore: 80 },
  { value: "good", label: "Buenos", minScore: 60 },
  { value: "all", label: "Todos", minScore: 0 },
];

const GOOD_TIER: ScoreTier = { value: "good", label: "Buenos", minScore: 60 };

export function tierForMinScore(minScore: number): ScoreTier {
  return SCORE_TIERS.find((tier) => minScore >= tier.minScore) ?? GOOD_TIER;
}

export function tierByValue(value: ScoreTierValue): ScoreTier {
  return SCORE_TIERS.find((tier) => tier.value === value) ?? GOOD_TIER;
}

export function countReaching(scores: readonly number[], minScore: number): number {
  return scores.filter((score) => score >= minScore).length;
}
