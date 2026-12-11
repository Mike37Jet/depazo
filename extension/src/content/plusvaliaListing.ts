import { readPlusvaliaListingPage } from "../sources/plusvalia/readPlusvaliaListingPage";
import { buildListingStatusReport } from "../watch/watchMessages";

const reading = readPlusvaliaListingPage(document, location.href);
if (reading !== null) {
  chrome.runtime.sendMessage(buildListingStatusReport(reading)).catch((error: unknown) => {
    console.error("depazo could not report the listing status", error);
  });
}
