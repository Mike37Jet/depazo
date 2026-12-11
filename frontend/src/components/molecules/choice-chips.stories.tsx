import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";
import { ChoiceChips } from "./choice-chips";

const meta = {
  component: ChoiceChips,
  args: {
    label: "Habitaciones mínimas",
    options: [
      { value: "", label: "Cualquiera" },
      { value: "1", label: "1+" },
      { value: "2", label: "2+" },
      { value: "3", label: "3+" },
      { value: "4", label: "4+" },
    ],
    value: "2",
    onChange: () => undefined,
  },
} satisfies Meta<typeof ChoiceChips>;
export default meta;

export const Interactive: StoryObj<typeof meta> = {
  render: function InteractiveChoiceChips(args) {
    const [value, setValue] = useState(args.value);
    return <ChoiceChips {...args} value={value} onChange={setValue} />;
  },
};
