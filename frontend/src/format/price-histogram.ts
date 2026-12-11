export interface PriceHistogram {
  lowest: number;
  highest: number;
  bucketWidth: number;
  counts: number[];
}

const BUCKET_COUNT = 24;
const PRICE_STEP = 50;
const UPPER_PERCENTILE = 0.95;

export function buildPriceHistogram(costs: readonly number[]): PriceHistogram | null {
  if (costs.length === 0) {
    return null;
  }
  const sorted = [...costs].sort((left, right) => left - right);
  const lowest = roundDown(sorted[0] ?? 0);
  const upperIndex = Math.min(sorted.length - 1, Math.floor(sorted.length * UPPER_PERCENTILE));
  const highest = Math.max(lowest + PRICE_STEP, roundUp(sorted[upperIndex] ?? lowest));
  const bucketWidth = (highest - lowest) / BUCKET_COUNT;
  const counts = Array.from({ length: BUCKET_COUNT }, () => 0);
  for (const cost of sorted) {
    const bucket = Math.min(
      BUCKET_COUNT - 1,
      Math.max(0, Math.floor((cost - lowest) / bucketWidth)),
    );
    counts[bucket] = (counts[bucket] ?? 0) + 1;
  }
  return { lowest, highest, bucketWidth, counts };
}

export function snapToPriceStep(amount: number): number {
  return Math.round(amount / PRICE_STEP) * PRICE_STEP;
}

function roundDown(amount: number): number {
  return Math.floor(amount / PRICE_STEP) * PRICE_STEP;
}

function roundUp(amount: number): number {
  return Math.ceil(amount / PRICE_STEP) * PRICE_STEP;
}
