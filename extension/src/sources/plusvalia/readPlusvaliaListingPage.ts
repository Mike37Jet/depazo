import { normalizeWhitespace } from "../listingText";
import { PLUSVALIA_ORIGIN } from "./parsePlusvaliaPage";

export const LISTING_STATUSES = ["published", "offline", "unrecognized"] as const;
export const LISTING_PAGE_PATH_PREFIX = "/propiedades/";

export type ListingStatus = (typeof LISTING_STATUSES)[number];

export interface PlusvaliaListingReading {
  externalId: string;
  status: ListingStatus;
}

const LISTING_PATH_PATTERN = /^\/propiedades\/[^?#]+-(\d{1,20})\.html$/;
const OFFLINE_NOTICE = "ya no está publicado";
const SELECTORS = {
  offlineNotice: ".offline-container .offline-disclaimer",
  title: "h1",
  canonical: 'link[rel="canonical"]',
} as const;

export function listingIdInUrl(url: string): string | null {
  if (!URL.canParse(url)) {
    return null;
  }
  const parsed = new URL(url);
  if (parsed.origin !== PLUSVALIA_ORIGIN) {
    return null;
  }
  return LISTING_PATH_PATTERN.exec(parsed.pathname)?.[1] ?? null;
}

export function readPlusvaliaListingPage(
  root: ParentNode,
  pageUrl: string,
): PlusvaliaListingReading | null {
  const externalId = listingIdInUrl(pageUrl);
  if (externalId === null) {
    return null;
  }
  return { externalId, status: statusOf(root, new URL(pageUrl).pathname) };
}

function statusOf(root: ParentNode, pathname: string): ListingStatus {
  if (textOf(root, SELECTORS.offlineNotice).includes(OFFLINE_NOTICE)) {
    return "offline";
  }
  const hasTitle = textOf(root, SELECTORS.title) !== "";
  return hasTitle && canonicalPathOf(root) === pathname ? "published" : "unrecognized";
}

function textOf(root: ParentNode, selector: string): string {
  return normalizeWhitespace(root.querySelector(selector)?.textContent ?? "");
}

function canonicalPathOf(root: ParentNode): string | null {
  const href = root.querySelector(SELECTORS.canonical)?.getAttribute("href");
  if (href === null || href === undefined || !URL.canParse(href)) {
    return null;
  }
  const canonical = new URL(href);
  return canonical.origin === PLUSVALIA_ORIGIN ? canonical.pathname : null;
}
