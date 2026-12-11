import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import {
  listingIdInUrl,
  readPlusvaliaListingPage,
} from "../../../src/sources/plusvalia/readPlusvaliaListingPage";

const PUBLISHED_URL =
  "https://www.plusvalia.com/propiedades/clasificado/alclapin-suite-de-renta-sector-la-carolina-151196219.html";
const OFFLINE_URL =
  "https://www.plusvalia.com/propiedades/clasificado/alclapin-cumbaya-94-m-sup2--en-renta-apartamento-por-estrenar-2-151482292.html";

function fixture(name: string): Document {
  const html = readFileSync(join(import.meta.dirname, "../../fixtures/plusvalia", name), "utf8");
  return new DOMParser().parseFromString(html, "text/html");
}

describe("readPlusvaliaListingPage", () => {
  it("reads a listing that is still published", () => {
    const reading = readPlusvaliaListingPage(fixture("listing_published.html"), PUBLISHED_URL);

    expect(reading).toEqual({ externalId: "151196219", status: "published" });
  });

  it("reads a listing the advertiser finished as offline", () => {
    const reading = readPlusvaliaListingPage(fixture("listing_offline.html"), OFFLINE_URL);

    expect(reading).toEqual({ externalId: "151482292", status: "offline" });
  });

  it("does not take a page whose canonical address is another listing as published", () => {
    const otherListingUrl = PUBLISHED_URL.replace("151196219", "151196220");

    const reading = readPlusvaliaListingPage(fixture("listing_published.html"), otherListingUrl);

    expect(reading).toEqual({ externalId: "151196220", status: "unrecognized" });
  });

  it("leaves a challenge or error page unrecognized", () => {
    const challenge = new DOMParser().parseFromString(
      "<html><head><title>Just a moment...</title></head><body><h1>www.plusvalia.com</h1></body></html>",
      "text/html",
    );

    expect(readPlusvaliaListingPage(challenge, PUBLISHED_URL)?.status).toBe("unrecognized");
  });

  it("ignores pages that are not a listing", () => {
    const reading = readPlusvaliaListingPage(
      fixture("listing_published.html"),
      "https://www.plusvalia.com/propiedades/ayuda.html",
    );

    expect(reading).toBeNull();
  });
});

describe("listingIdInUrl", () => {
  it("takes the identifier at the end of a listing address", () => {
    expect(listingIdInUrl(`${PUBLISHED_URL}?n_src=Listado`)).toBe("151196219");
  });

  it.each([
    "https://evil.example/propiedades/clasificado/depa-151196219.html",
    "http://www.plusvalia.com/propiedades/clasificado/depa-151196219.html",
    "https://www.plusvalia.com/alquiler/departamentos-151196219.html",
    "not a url",
  ])("rejects %s", (url) => {
    expect(listingIdInUrl(url)).toBeNull();
  });
});
