import { useId } from "react";
import { formatUsd } from "../../format/currency";
import type { PriceHistogram } from "../../format/price-histogram";
import { Input } from "../atoms/input";
import { joinClassNames } from "../class-names";

export interface PriceRangeFieldProps {
  histogram: PriceHistogram | null;
  minValue: string;
  maxValue: string;
  minError?: string | undefined;
  maxError?: string | undefined;
  onMinChange: (value: string) => void;
  onMaxChange: (value: string) => void;
}

const PRICE_STEP = 50;
const PERCENT = 100;

export function PriceRangeField({
  histogram,
  minValue,
  maxValue,
  minError,
  maxError,
  onMinChange,
  onMaxChange,
}: PriceRangeFieldProps) {
  const fieldId = useId();
  return (
    <div className="flex flex-col gap-3 px-4 py-3">
      {histogram && (
        <PriceSlider
          histogram={histogram}
          minValue={minValue}
          maxValue={maxValue}
          onMinChange={onMinChange}
          onMaxChange={onMaxChange}
        />
      )}
      <div className="grid grid-cols-2 gap-3">
        <AmountInput
          id={`${fieldId}-min`}
          label="Mínimo al mes (USD)"
          placeholder="Sin mínimo"
          value={minValue}
          error={minError}
          onChange={onMinChange}
        />
        <AmountInput
          id={`${fieldId}-max`}
          label="Máximo al mes (USD)"
          placeholder="900"
          value={maxValue}
          error={maxError}
          isRequired
          onChange={onMaxChange}
        />
      </div>
    </div>
  );
}

interface PriceSliderProps {
  histogram: PriceHistogram;
  minValue: string;
  maxValue: string;
  onMinChange: (value: string) => void;
  onMaxChange: (value: string) => void;
}

function PriceSlider({
  histogram,
  minValue,
  maxValue,
  onMinChange,
  onMaxChange,
}: PriceSliderProps) {
  const { lowest, highest, bucketWidth, counts } = histogram;
  const clamp = (amount: number) => Math.min(highest, Math.max(lowest, amount));
  const low = clamp(Number(minValue) || lowest);
  const high = clamp(Number(maxValue) || highest);
  const tallest = Math.max(1, ...counts);
  const share = (amount: number) => ((amount - lowest) / (highest - lowest)) * PERCENT;
  return (
    <div className="flex flex-col gap-1">
      <div aria-hidden="true" className="flex h-14 items-end gap-px">
        {counts.map((count, index) => {
          const bucketStart = lowest + index * bucketWidth;
          const isInRange = bucketStart + bucketWidth > low && bucketStart < high;
          return (
            <span
              // biome-ignore lint/suspicious/noArrayIndexKey: buckets are positional and never reorder
              key={index}
              className={joinClassNames(
                "flex-1 rounded-t-full transition-colors duration-fade",
                isInRange ? "bg-accent" : "bg-separator",
              )}
              style={{ height: `${Math.max(4, (count / tallest) * PERCENT)}%` }}
            />
          );
        })}
      </div>
      <div className="range-pair relative h-11">
        <span
          aria-hidden="true"
          className="range-pair-fill"
          style={{ left: `${share(low)}%`, right: `${PERCENT - share(high)}%` }}
        />
        <input
          type="range"
          className="range"
          aria-label="Precio mínimo"
          aria-valuetext={formatUsd(low)}
          min={lowest}
          max={highest}
          step={PRICE_STEP}
          value={low}
          onChange={(event) => {
            const amount = Math.min(Number(event.currentTarget.value), high - PRICE_STEP);
            onMinChange(amount <= lowest ? "" : String(amount));
          }}
        />
        <input
          type="range"
          className="range"
          aria-label="Precio máximo"
          aria-valuetext={formatUsd(high)}
          min={lowest}
          max={highest}
          step={PRICE_STEP}
          value={high}
          onChange={(event) =>
            onMaxChange(String(Math.max(Number(event.currentTarget.value), low + PRICE_STEP)))
          }
        />
      </div>
      <div className="flex justify-between text-caption-1 text-label-2 tabular-nums">
        <span>{formatUsd(lowest)}</span>
        <span>{formatUsd(highest)}+</span>
      </div>
    </div>
  );
}

interface AmountInputProps {
  id: string;
  label: string;
  placeholder: string;
  value: string;
  error: string | undefined;
  isRequired?: boolean;
  onChange: (value: string) => void;
}

function AmountInput({
  id,
  label,
  placeholder,
  value,
  error,
  isRequired = false,
  onChange,
}: AmountInputProps) {
  const errorId = `${id}-error`;
  return (
    <div className="flex flex-col gap-1">
      <div className="text-footnote text-label-2">
        <label htmlFor={id}>{label}</label>
        {isRequired && (
          <span aria-hidden="true" className="text-danger">
            {"\u00a0*"}
          </span>
        )}
      </div>
      <Input
        id={id}
        inputMode="decimal"
        placeholder={placeholder}
        required={isRequired}
        value={value}
        isInvalid={Boolean(error)}
        aria-describedby={error ? errorId : undefined}
        onChange={(event) => onChange(event.currentTarget.value)}
        className="tabular-nums"
      />
      {error && (
        <p id={errorId} className="text-footnote text-danger">
          {error}
        </p>
      )}
    </div>
  );
}
