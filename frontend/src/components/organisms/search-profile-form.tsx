import { type FormEvent, useEffect, useId, useState } from "react";
import type { PlaceOption } from "../../format/place-name";
import { buildPriceHistogram } from "../../format/price-histogram";
import {
  countReaching,
  SCORE_TIERS,
  type ScoreTierValue,
  tierByValue,
  tierForMinScore,
} from "../../format/score-tiers";
import { describeSuggestion } from "../../format/search-suggestions";
import type { SearchPreview, SearchProfile, SearchProfileInput } from "../../services/api-client";
import { Button } from "../atoms/button";
import { SegmentedControl } from "../atoms/segmented-control";
import { Switch } from "../atoms/switch";
import { joinClassNames } from "../class-names";
import { ChoiceChips, type ChoiceOption } from "../molecules/choice-chips";
import { FieldRow } from "../molecules/field-row";
import { InsetGroup } from "../molecules/inset-group";
import { PriceRangeField } from "../molecules/price-range-field";
import { StatusMessage } from "../molecules/status-message";
import { TagInput } from "../molecules/tag-input";
import {
  applySuggestion,
  type SearchProfileFormErrors,
  type SearchProfileFormValues,
  toFormValues,
  validateSearchProfile,
} from "./search-profile-form-model";

export interface SearchProfileFormProps {
  profile: SearchProfile | null;
  draft?: Omit<SearchProfile, "weights"> | undefined;
  preview?: SearchPreview | undefined;
  isPreviewStale?: boolean;
  isSaving: boolean;
  isFooterSticky?: boolean;
  status: { tone: "success" | "error"; message: string } | null;
  neighborhoodOptions?: PlaceOption[] | undefined;
  onDraftChange?: (input: SearchProfileInput | null) => void;
  onSave: (input: SearchProfileInput) => void;
}

const ANY = "";
const FEW_RESULTS = 3;

const MIN_BEDROOM_OPTIONS = choices(ANY, "Cualquiera", [1, 2, 3, 4], (count) => `${count}+`);
const MAX_BEDROOM_OPTIONS = choices(ANY, "Sin máximo", [1, 2, 3, 4], String);
const BATHROOM_OPTIONS = choices(ANY, "Cualquiera", [1, 2, 3], (count) => `${count}+`);
const AREA_OPTIONS = choices(ANY, "Cualquiera", [40, 60, 80], (area) => `${area}+ m²`);

export function SearchProfileForm({
  profile,
  draft,
  preview,
  isPreviewStale = false,
  isSaving,
  isFooterSticky = false,
  status,
  neighborhoodOptions,
  onDraftChange,
  onSave,
}: SearchProfileFormProps) {
  const [values, setValues] = useState<SearchProfileFormValues>(() =>
    snapToTier(toFormValues(draft ?? profile)),
  );
  const [errors, setErrors] = useState<SearchProfileFormErrors>({});
  const formId = useId();
  const [isStatusVisible, setIsStatusVisible] = useState(false);
  const weights = profile?.weights;

  const statusIdentity = status ? `${status.tone}:${status.message}` : null;

  useEffect(() => {
    setIsStatusVisible(statusIdentity !== null);
  }, [statusIdentity]);

  useEffect(() => {
    const outcome = validateSearchProfile(values, weights);
    onDraftChange?.(outcome.isValid ? outcome.input : null);
  }, [values, weights, onDraftChange]);

  const update = <Field extends keyof SearchProfileFormValues>(
    field: Field,
    value: SearchProfileFormValues[Field],
  ) => {
    setIsStatusVisible(false);
    setValues((current) => ({ ...current, [field]: value }));
  };

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const outcome = validateSearchProfile(values, weights);
    if (!outcome.isValid) {
      setErrors(outcome.errors);
      return;
    }
    setErrors({});
    onSave(outcome.input);
  };

  const tier = tierForMinScore(Number(values.minScore));
  const scores = preview?.match_scores;
  const resultCount = scores ? countReaching(scores, tier.minScore) : null;
  const histogram = preview ? buildPriceHistogram(preview.monthly_costs_usd) : null;
  const suggestions =
    preview && resultCount !== null && resultCount <= FEW_RESULTS ? preview.suggestions : [];

  return (
    <form noValidate onSubmit={submit} className="flex flex-col gap-6">
      <InsetGroup
        title="Precio al mes"
        footer="* Obligatorio. Las barras muestran cuántos anuncios hay en cada precio con tus demás filtros. La alícuota son los gastos de condominio."
      >
        <PriceRangeField
          histogram={histogram}
          minValue={values.minMonthlyCost}
          maxValue={values.maxMonthlyCost}
          minError={errors.minMonthlyCost}
          maxError={errors.maxMonthlyCost}
          onMinChange={(amount) => update("minMonthlyCost", amount)}
          onMaxChange={(amount) => update("maxMonthlyCost", amount)}
        />
        <FieldRow label="Incluir alícuota" labelId={`${formId}-condo-label`}>
          <div className="flex justify-end">
            <Switch
              isChecked={values.isCondoFeeInBudget}
              onCheckedChange={(isChecked) => update("isCondoFeeInBudget", isChecked)}
              labelledBy={`${formId}-condo-label`}
            />
          </div>
        </FieldRow>
      </InsetGroup>

      <InsetGroup title="Espacio">
        <ChoiceChips
          label="Habitaciones mínimas"
          options={withSavedValue(MIN_BEDROOM_OPTIONS, values.minBedrooms, (count) => `${count}+`)}
          value={values.minBedrooms}
          onChange={(count) => update("minBedrooms", count)}
        />
        <ChoiceChips
          label="Habitaciones máximas"
          options={withSavedValue(MAX_BEDROOM_OPTIONS, values.maxBedrooms, String)}
          value={values.maxBedrooms}
          onChange={(count) => update("maxBedrooms", count)}
        />
        {errors.maxBedrooms && (
          <p className="px-4 pb-3 text-footnote text-danger">{errors.maxBedrooms}</p>
        )}
        <ChoiceChips
          label="Baños mínimos"
          options={withSavedValue(BATHROOM_OPTIONS, values.minBathrooms, (count) => `${count}+`)}
          value={values.minBathrooms}
          onChange={(count) => update("minBathrooms", count)}
        />
        <ChoiceChips
          label="Área mínima"
          options={withSavedValue(AREA_OPTIONS, values.minArea, (area) => `${area}+ m²`)}
          value={values.minArea}
          onChange={(area) => update("minArea", area)}
        />
      </InsetGroup>

      <InsetGroup
        title="Sectores"
        footer="Elige sectores de la lista, que sale de los anuncios reales. Los preferidos suben el puntaje; los excluidos se descartan."
      >
        <TagInput
          label="Preferidos"
          placeholder="Busca un sector, ej. La Carolina"
          values={values.preferredNeighborhoods}
          options={neighborhoodOptions}
          onChange={(names) => update("preferredNeighborhoods", names)}
        />
        <TagInput
          label="Excluidos"
          placeholder="Busca un sector, ej. Carcelén"
          values={values.excludedNeighborhoods}
          options={neighborhoodOptions}
          onChange={(names) => update("excludedNeighborhoods", names)}
        />
        {errors.excludedNeighborhoods && (
          <p className="px-4 py-2 text-footnote text-danger">{errors.excludedNeighborhoods}</p>
        )}
      </InsetGroup>

      <InsetGroup
        title="Qué tan exigente"
        footer="Cada anuncio recibe un puntaje según su precio, su área y su sector. Te avisaremos solo de los que estén en el nivel que elijas."
      >
        <div className="flex flex-col px-4 py-3">
          <SegmentedControl<ScoreTierValue>
            label="Qué tan exigente"
            options={SCORE_TIERS.map((option) => ({
              value: option.value,
              label: scores
                ? `${option.label} · ${countReaching(scores, option.minScore)}`
                : option.label,
            }))}
            value={tier.value}
            onChange={(value) => update("minScore", String(tierByValue(value).minScore))}
          />
        </div>
      </InsetGroup>

      {suggestions.length > 0 && (
        <section aria-label="Para ver más departamentos" className="flex flex-col gap-2">
          <h2 className="px-4 text-footnote text-label-2 uppercase">Para ver más departamentos</h2>
          <ul className="flex flex-wrap gap-2">
            {suggestions.map((suggestion) => (
              <li key={suggestion.relaxation}>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => setValues((current) => applySuggestion(current, suggestion))}
                >
                  {describeSuggestion(suggestion)}
                </Button>
              </li>
            ))}
          </ul>
        </section>
      )}

      {status && isStatusVisible && <StatusMessage tone={status.tone} message={status.message} />}

      {!isFooterSticky && resultCount !== null && (
        <p aria-live="polite" className="px-4 text-subhead text-label-2">
          {describeResultCount(resultCount, isPreviewStale)}
        </p>
      )}

      <div
        className={joinClassNames(
          isFooterSticky &&
            "glass glass-regular sticky bottom-0 -mx-4 rounded-xl p-4 pb-[calc(1rem+var(--safe-bottom))]",
        )}
      >
        <Button type="submit" isFullWidth disabled={isSaving} aria-live="polite">
          {submitLabel(isSaving, isFooterSticky ? resultCount : null, isPreviewStale)}
        </Button>
      </div>
    </form>
  );
}

function submitLabel(isSaving: boolean, resultCount: number | null, isStale: boolean): string {
  if (isSaving) {
    return "Guardando…";
  }
  if (resultCount === null || isStale) {
    return "Guardar búsqueda";
  }
  if (resultCount === 0) {
    return "Guardar y avisarme de nuevos";
  }
  return resultCount === 1 ? "Ver 1 departamento" : `Ver ${resultCount} departamentos`;
}

function describeResultCount(resultCount: number, isStale: boolean): string {
  if (isStale) {
    return "Contando departamentos…";
  }
  if (resultCount === 0) {
    return "Con estos filtros no hay departamentos ahora; te avisaremos cuando aparezcan.";
  }
  return resultCount === 1
    ? "Con estos filtros verás 1 departamento."
    : `Con estos filtros verás ${resultCount} departamentos.`;
}

function snapToTier(values: SearchProfileFormValues): SearchProfileFormValues {
  return { ...values, minScore: String(tierForMinScore(Number(values.minScore)).minScore) };
}

function choices(
  anyValue: string,
  anyLabel: string,
  amounts: number[],
  describe: (amount: number) => string,
): ChoiceOption[] {
  return [
    { value: anyValue, label: anyLabel },
    ...amounts.map((amount) => ({ value: String(amount), label: describe(amount) })),
  ];
}

function withSavedValue(
  options: ChoiceOption[],
  saved: string,
  describe: (amount: number) => string,
): ChoiceOption[] {
  if (options.some((option) => option.value === saved)) {
    return options;
  }
  return [...options, { value: saved, label: describe(Number(saved)) }];
}
