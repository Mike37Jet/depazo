import type { Meta, StoryObj } from "@storybook/react-vite";
import { FilterSheet } from "./filter-sheet";
import { SearchProfileForm } from "./search-profile-form";

const PROFILE = {
  max_monthly_cost_usd: 900,
  min_monthly_cost_usd: null,
  is_condo_fee_in_budget: true,
  min_bedrooms: 2,
  max_bedrooms: null,
  min_bathrooms: null,
  min_area_m2: null,
  preferred_neighborhoods: ["La Carolina"],
  excluded_neighborhoods: [],
  weights: { price: 0.5, area: 0.25, neighborhood: 0.25 },
  min_score: 60,
};

const PREVIEW = {
  match_count: 2,
  match_scores: [88, 71, 52, 44, 30],
  monthly_costs_usd: [
    380, 420, 450, 480, 500, 520, 550, 550, 580, 600, 600, 620, 650, 650, 680, 700, 700, 720, 750,
    780, 800, 850, 900, 950, 1000, 1100, 1200, 1400,
  ],
  suggestions: [
    { relaxation: "raise_max_cost" as const, gained_count: 6, max_monthly_cost_usd: 1000 },
    { relaxation: "drop_min_bedrooms" as const, gained_count: 4, max_monthly_cost_usd: null },
  ],
};

const meta = {
  component: FilterSheet,
  args: {
    isOpen: true,
    onOpenChange: () => undefined,
    children: (
      <SearchProfileForm
        profile={PROFILE}
        preview={PREVIEW}
        isSaving={false}
        isFooterSticky
        status={null}
        onSave={() => undefined}
      />
    ),
  },
} satisfies Meta<typeof FilterSheet>;
export default meta;

export const Open: StoryObj<typeof meta> = {};
