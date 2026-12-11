import { HttpResponse, http } from "msw";
import { setupServer } from "msw/node";

export const API_BASE_URL = "http://api.test";

export const NEIGHBORHOODS = [
  { name: "La Carolina", listing_count: 154 },
  { name: "Cumbayá", listing_count: 30 },
  { name: "Carcelén", listing_count: 12 },
];

export const SEARCH_PREVIEW = {
  match_count: 3,
  match_scores: [91, 74, 62, 40],
  monthly_costs_usd: [450, 520, 610, 700, 880, 990],
  suggestions: [],
};

export const server = setupServer(
  http.get(`${API_BASE_URL}/me/search-profile`, () => new HttpResponse(null, { status: 404 })),
  http.get(`${API_BASE_URL}/neighborhoods`, () =>
    HttpResponse.json({ neighborhoods: NEIGHBORHOODS }),
  ),
  http.post(`${API_BASE_URL}/me/search-profile/preview`, () => HttpResponse.json(SEARCH_PREVIEW)),
);
