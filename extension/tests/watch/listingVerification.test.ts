import { describe, expect, it } from "vitest";
import {
  buildVerificationRequest,
  MAX_KEPT_RESULTS,
  verificationOutcomeFrom,
  withoutSentResults,
} from "../../src/watch/listingVerification";
import { aVerificationTarget } from "./watchFakes";

describe("verificationOutcomeFrom", () => {
  it("reads the listings the host wants verified", () => {
    const due = [aVerificationTarget("101"), aVerificationTarget("102")];

    const outcome = verificationOutcomeFrom({ ok: true, retired: 1, confirmed: 2, due });

    expect(outcome).toEqual({ kind: "answered", due });
  });

  it("fails on an error reply", () => {
    expect(verificationOutcomeFrom({ ok: false, error: "unavailable" })).toEqual({
      kind: "failed",
    });
  });

  it.each([
    ["another host", "https://evil.example/propiedades/clasificado/depa-101.html"],
    ["another listing", "https://www.plusvalia.com/propiedades/clasificado/depa-999.html"],
    ["a search page", "https://www.plusvalia.com/alquiler/departamentos.html"],
  ])("fails when a listing points to %s", (_, url) => {
    const reply = { ok: true, retired: 0, confirmed: 0, due: [{ externalId: "101", url }] };

    expect(verificationOutcomeFrom(reply)).toEqual({ kind: "failed" });
  });

  it("fails when the host asks for more listings than one cycle verifies", () => {
    const due = ["1", "2", "3", "4", "5", "6"].map(aVerificationTarget);

    expect(verificationOutcomeFrom({ ok: true, retired: 0, confirmed: 0, due })).toEqual({
      kind: "failed",
    });
  });
});

describe("buildVerificationRequest", () => {
  it("sends only the most recent results", () => {
    const results = Array.from({ length: MAX_KEPT_RESULTS + 3 }, (_, index) => ({
      externalId: String(index),
      status: "published" as const,
    }));

    const request = buildVerificationRequest(results, 3);

    expect(request.format).toBe("depazo.verification");
    expect(request.results).toHaveLength(MAX_KEPT_RESULTS);
    expect(request.results[0]?.externalId).toBe("3");
  });
});

describe("withoutSentResults", () => {
  it("keeps the results recorded after the request left", () => {
    const sent = [{ externalId: "1", status: "offline" as const }];
    const kept = [...sent, { externalId: "2", status: "published" as const }];

    expect(withoutSentResults(kept, sent)).toEqual([{ externalId: "2", status: "published" }]);
  });
});
