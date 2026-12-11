import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";
import { buildPriceHistogram } from "../../format/price-histogram";
import { PriceRangeField } from "./price-range-field";

const QUITO_RENTS = [
  380, 420, 450, 480, 500, 520, 550, 550, 580, 600, 600, 620, 650, 650, 680, 700, 700, 720, 750,
  780, 800, 850, 900, 950, 1000, 1100, 1200, 1400,
];

const meta = {
  component: PriceRangeField,
  args: {
    histogram: buildPriceHistogram(QUITO_RENTS),
    minValue: "",
    maxValue: "900",
    onMinChange: () => undefined,
    onMaxChange: () => undefined,
  },
} satisfies Meta<typeof PriceRangeField>;
export default meta;

export const Interactive: StoryObj<typeof meta> = {
  render: function InteractivePriceRange(args) {
    const [minValue, setMinValue] = useState(args.minValue);
    const [maxValue, setMaxValue] = useState(args.maxValue);
    return (
      <PriceRangeField
        {...args}
        minValue={minValue}
        maxValue={maxValue}
        onMinChange={setMinValue}
        onMaxChange={setMaxValue}
      />
    );
  },
};

export const WithoutListings: StoryObj<typeof meta> = { args: { histogram: null } };

export const WithError: StoryObj<typeof meta> = {
  args: { maxValue: "", maxError: "Escribe tu presupuesto máximo en dólares, por ejemplo 900." },
};
