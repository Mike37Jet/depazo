import type { SearchSuggestion } from "../services/api-client";
import { formatUsd } from "./currency";

const RELAXATION_LABELS: Record<
  Exclude<SearchSuggestion["relaxation"], "raise_max_cost">,
  string
> = {
  drop_min_cost: "Quitar el precio mínimo",
  drop_min_bedrooms: "Quitar el mínimo de habitaciones",
  drop_max_bedrooms: "Quitar el máximo de habitaciones",
  drop_min_bathrooms: "Quitar el mínimo de baños",
  drop_min_area: "Quitar el área mínima",
};

export function describeSuggestion(suggestion: SearchSuggestion): string {
  const gained = `+${suggestion.gained_count}`;
  if (suggestion.relaxation === "raise_max_cost") {
    const budget = suggestion.max_monthly_cost_usd ?? 0;
    return `Subir a ${formatUsd(budget)} · ${gained}`;
  }
  return `${RELAXATION_LABELS[suggestion.relaxation]} · ${gained}`;
}
