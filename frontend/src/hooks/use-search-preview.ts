import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import type { SearchProfileInput } from "../services/api-client";
import { useServices } from "../services/services-context";

const PREVIEW_DELAY_MS = 300;

export function useSearchPreview() {
  const { api } = useServices();
  const [draft, setDraft] = useState<SearchProfileInput | null>(null);
  const [settledDraft, setSettledDraft] = useState<SearchProfileInput | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setSettledDraft(draft), PREVIEW_DELAY_MS);
    return () => window.clearTimeout(timer);
  }, [draft]);

  const preview = useQuery({
    queryKey: ["search-preview", settledDraft],
    queryFn: () => (settledDraft ? api.previewSearchProfile(settledDraft) : null),
    enabled: settledDraft !== null,
    placeholderData: keepPreviousData,
  });

  return {
    preview: preview.data ?? undefined,
    isStale: draft !== settledDraft || preview.isPlaceholderData || draft === null,
    onDraftChange: setDraft,
  };
}
