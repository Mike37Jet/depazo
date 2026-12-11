import { describe, expect, it } from "vitest";
import { buildListingStatusReport } from "../../src/watch/watchMessages";
import { WATCH_URL } from "../../src/watch/watchSchedule";
import {
  aPageReport,
  aVerificationTarget,
  FakeBrowser,
  listingsNumbered,
  MIDMORNING,
  verifyWithReply,
  WATCH_TAB_ID,
  watchingState,
} from "./watchFakes";

const AWAITING_SINCE = MIDMORNING.toISOString();

function verifyingState(externalId: string, queued: readonly string[] = []) {
  return watchingState({
    verifyingExternalId: externalId,
    verificationQueue: queued.map(aVerificationTarget),
    awaitingReportSince: AWAITING_SINCE,
  });
}

function statusOf(externalId: string, status: "published" | "offline" | "unrecognized") {
  return buildListingStatusReport({ externalId, status });
}

describe("listing verification", () => {
  it("asks the host what to verify once the cycle reads the search, then opens the first listing", async () => {
    const browser = new FakeBrowser(watchingState());
    const watch = browser.createWatch();
    await watch.runCycle();
    await watch.acceptPageReport(aPageReport(listingsNumbered(2)), WATCH_TAB_ID);

    await verifyWithReply(browser, watch, {
      kind: "answered",
      due: [aVerificationTarget("101"), aVerificationTarget("102")],
    });

    expect(browser.verifications.map((pending) => pending.request)).toEqual([
      { format: "depazo.verification", version: 1, results: [], limit: 3 },
    ]);
    expect(browser.shownUrls).toEqual([aVerificationTarget("101").url]);
    expect(browser.state.verifyingExternalId).toBe("101");
    expect(browser.state.verificationQueue).toEqual([aVerificationTarget("102")]);
    expect(browser.reportDeadlines).toHaveLength(2);
  });

  it("verifies only once per cycle", async () => {
    const browser = new FakeBrowser(watchingState({ isVerificationDue: true }));
    const watch = browser.createWatch();
    await verifyWithReply(browser, watch, { kind: "answered", due: [] });

    await verifyWithReply(browser, watch, { kind: "answered", due: [] });

    expect(browser.verifications).toHaveLength(1);
  });

  it("verifies only after the catch-up page of the cycle", async () => {
    const browser = new FakeBrowser(watchingState({ nextCatchUpPage: 2 }));
    const watch = browser.createWatch();
    await watch.runCycle();
    await watch.acceptPageReport(aPageReport(listingsNumbered(2)), WATCH_TAB_ID);
    const isDueBeforeCatchUp = browser.state.isVerificationDue;

    await watch.acceptPageReport(aPageReport(listingsNumbered(3)), WATCH_TAB_ID);

    expect(isDueBeforeCatchUp).toBe(false);
    expect(browser.state.isVerificationDue).toBe(true);
  });

  it("moves on to the next listing and back to the search after the last one", async () => {
    const browser = new FakeBrowser(verifyingState("101", ["102"]));
    const watch = browser.createWatch();

    await watch.acceptListingStatus(statusOf("101", "offline"), WATCH_TAB_ID);
    await watch.acceptListingStatus(statusOf("102", "published"), WATCH_TAB_ID);

    expect(browser.shownUrls).toEqual([aVerificationTarget("102").url, WATCH_URL]);
    expect(browser.state.verificationResults).toEqual([
      { externalId: "101", status: "offline" },
      { externalId: "102", status: "published" },
    ]);
    expect(browser.state.verifyingExternalId).toBeNull();
    expect(browser.state.awaitingReportSince).toBeNull();
  });

  it("records nothing for a page it could not read", async () => {
    const browser = new FakeBrowser(verifyingState("101"));

    const isAccepted = await browser
      .createWatch()
      .acceptListingStatus(statusOf("101", "unrecognized"), WATCH_TAB_ID);

    expect(isAccepted).toBe(true);
    expect(browser.state.verificationResults).toEqual([]);
    expect(browser.shownUrls).toEqual([WATCH_URL]);
  });

  it.each([
    ["another listing", statusOf("999", "offline"), WATCH_TAB_ID],
    ["another tab", statusOf("101", "offline"), WATCH_TAB_ID + 1],
  ])("ignores a status from %s", async (_, report, tabId) => {
    const browser = new FakeBrowser(verifyingState("101"));

    const isAccepted = await browser.createWatch().acceptListingStatus(report, tabId);

    expect(isAccepted).toBe(false);
    expect(browser.state.verificationResults).toEqual([]);
  });

  it("ignores search page reports while it verifies a listing", async () => {
    const browser = new FakeBrowser(verifyingState("101"));

    const isAccepted = await browser
      .createWatch()
      .acceptPageReport(aPageReport(listingsNumbered(2)), WATCH_TAB_ID);

    expect(isAccepted).toBe(false);
    expect(browser.pendingListings).toEqual([]);
  });

  it("sends the kept results with the next request and forgets them once answered", async () => {
    const results = [{ externalId: "101", status: "offline" as const }];
    const browser = new FakeBrowser(
      watchingState({ isVerificationDue: true, verificationResults: results }),
    );

    await verifyWithReply(browser, browser.createWatch(), { kind: "answered", due: [] });

    expect(browser.verifications[0]?.request.results).toEqual(results);
    expect(browser.state.verificationResults).toEqual([]);
    expect(browser.shownUrls).toEqual([]);
  });

  it("keeps the results when the host does not answer", async () => {
    const results = [{ externalId: "101", status: "offline" as const }];
    const browser = new FakeBrowser(
      watchingState({ isVerificationDue: true, verificationResults: results }),
    );

    await verifyWithReply(browser, browser.createWatch(), { kind: "failed" });

    expect(browser.state.verificationResults).toEqual(results);
    expect(browser.shownUrls).toEqual([]);
  });

  it("opens no listing when a new cycle started while the host was answering", async () => {
    const browser = new FakeBrowser(watchingState({ isVerificationDue: true }));
    const watch = browser.createWatch();
    const verifying = watch.verifyListings();
    await new Promise((resolve) => setTimeout(resolve, 0));
    browser.state = { ...browser.state, awaitingReportSince: AWAITING_SINCE };

    browser.verifications[0]?.reply({ kind: "answered", due: [aVerificationTarget("101")] });
    await verifying;

    expect(browser.shownUrls).toEqual([]);
    expect(browser.state.verifyingExternalId).toBeNull();
  });

  it.each([
    ["offline", { isOnline: false, now: MIDMORNING }],
    ["outside active hours", { isOnline: true, now: new Date(2026, 10, 14, 22, 30, 0) }],
  ])("does not ask the host while %s", async (_, conditions) => {
    const browser = new FakeBrowser(watchingState({ isVerificationDue: true }));
    browser.isOnline = conditions.isOnline;
    browser.now = conditions.now;

    await verifyWithReply(browser, browser.createWatch(), { kind: "answered", due: [] });

    expect(browser.verifications).toEqual([]);
  });

  it("stops until resumed when a listing page does not report in time", async () => {
    const browser = new FakeBrowser(verifyingState("101", ["102"]));
    browser.advanceSeconds(61);

    await browser.createWatch().enforceReportDeadline();

    expect(browser.state.attentionReason).toBe("noReport");
    expect(browser.state.verifyingExternalId).toBeNull();
    expect(browser.state.verificationQueue).toEqual([]);
  });

  it("drops the listings still queued when the owner turns watching off", async () => {
    const browser = new FakeBrowser(verifyingState("101", ["102"]));

    await browser.createWatch().setEnabled(false);

    expect(browser.state.verifyingExternalId).toBeNull();
    expect(browser.state.verificationQueue).toEqual([]);
  });
});
