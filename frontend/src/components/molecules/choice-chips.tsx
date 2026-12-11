import { joinClassNames } from "../class-names";

export interface ChoiceOption {
  value: string;
  label: string;
}

export interface ChoiceChipsProps {
  label: string;
  options: ChoiceOption[];
  value: string;
  onChange: (value: string) => void;
}

export function ChoiceChips({ label, options, value, onChange }: ChoiceChipsProps) {
  return (
    <fieldset className="m-0 min-w-0 border-0 px-4 py-3">
      <legend className="float-left mb-2 w-full p-0 text-subhead text-label">{label}</legend>
      <div className="clear-left flex flex-wrap gap-1.5">
        {options.map((option) => {
          const isSelected = option.value === value;
          return (
            <button
              key={option.value}
              type="button"
              aria-pressed={isSelected}
              onClick={() => onChange(option.value)}
              className={joinClassNames(
                "pressable min-h-11 min-w-11 rounded-full px-3 text-subhead font-medium transition-colors duration-fade",
                isSelected
                  ? "bg-label text-surface"
                  : "bg-surface-2 text-label shadow-[inset_0_0_0_1px_var(--separator)]",
              )}
            >
              {option.label}
            </button>
          );
        })}
      </div>
    </fieldset>
  );
}
