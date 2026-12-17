import test from "node:test";
import assert from "node:assert/strict";
import { highlightFuzzy, truncateDescription } from "../traffic-app/src/utils/helpers.js";
import { formatDateKey, formatDateTime, toDate } from "../traffic-app/src/utils/i18n.js";
import { formatIncidentType, incidentArea, incidentCategory } from "../traffic-app/src/utils/incidentAppearance.js";

const mark = (text) => `<mark class="search-highlight">${text}</mark>`;

test("search words cannot match inside the highlight markup or HTML entities", () => {
  assert.equal(highlightFuzzy("Class action on Mark St", "mark class"), `${mark("Class")} action on ${mark("Mark")} St`);
  assert.equal(highlightFuzzy("5th & Main amp", "amp"), `5th &amp; Main ${mark("amp")}`);
  assert.equal(highlightFuzzy("I-5 & Main", "& main"), `I-5 ${mark("&amp; Main")}`);
  assert.equal(highlightFuzzy("<img onerror=x>", "img"), `&lt;${mark("img")} onerror=x&gt;`);
  assert.equal(highlightFuzzy("I-8 (west)", "(west"), `I-8 ${mark("(west")})`);
  assert.equal(highlightFuzzy("Plain", "  "), "Plain");
});

test("zoneless API timestamps are San Diego time in both halves of the year", () => {
  assert.equal(toDate("2026-12-16 23:13:00").toISOString(), "2026-12-17T07:13:00.000Z");
  assert.equal(toDate("2026-07-30 14:23:00").toISOString(), "2026-07-30T21:23:00.000Z");
  assert.equal(toDate("2026-03-08 03:30:00").toISOString(), "2026-03-08T10:30:00.000Z");
  assert.equal(toDate("2026-09-19T12:00:00Z").toISOString(), "2026-09-19T12:00:00.000Z");
  assert.equal(toDate("not a date"), null);
  assert.equal(formatDateTime("2026-12-16 23:13:00", { hour: "numeric", minute: "2-digit" }).replace(/\s/g, " "), "11:13 PM");
  assert.equal(formatDateKey("2026-12-16 23:13:00"), "2026-12-16");
});

test("incident types read consistently and resolve a category in any case", () => {
  assert.equal(formatIncidentType("TRAFFIC ACCIDENT"), "Traffic Accident");
  assert.equal(formatIncidentType("REPORT OF DEATH"), "Report of Death");
  assert.equal(formatIncidentType("MISD HIT/RUN"), "Misd Hit/Run");
  assert.equal(formatIncidentType("SIG Alert"), "SIG Alert");
  assert.equal(incidentCategory("Traffic Accident (L1)"), "collision");
  assert.equal(incidentCategory("VEGETATION FIRE"), "fire");
  assert.equal(incidentCategory("Structure Residential"), "fire");
  assert.equal(incidentCategory("DISCHARGING FIREARMS"), "police");
  assert.equal(incidentCategory("MURDER"), "police");
  assert.equal(incidentCategory(undefined), "other");
});

test("the area is dropped when it repeats the location", () => {
  assert.equal(incidentArea({ location: "Downtown San Diego", neighborhood: "downtown" }), "");
  assert.equal(incidentArea({ location: "I-5", neighborhood: "N/A" }), "");
  assert.equal(incidentArea({ location: "I-5", neighborhood: "Mission Bay" }), "Mission Bay");
});

test("shortened descriptions end in an ellipsis", () => {
  assert.match(truncateDescription("Road blocked. ".repeat(30)), /\S…$/);
});

test("headlines fit the API's filter limit and drop radio codes", async () => {
  const { HEADLINE_TYPES, selectHeadlines, withoutRadioCode } = await import("../traffic-app/src/utils/headlines.js");
  // The server reads only the first 25 type filters, each up to 80 characters.
  assert.ok(HEADLINE_TYPES.length <= 25);
  assert.ok(HEADLINE_TYPES.every((type) => type.length <= 80));
  assert.equal(withoutRadioCode("116 - DISCHARGE OF A FIREARM"), "DISCHARGE OF A FIREARM");
  assert.equal(withoutRadioCode("Structure Fire - Comm / Apt"), "Structure Fire - Comm / Apt");
  assert.equal(formatIncidentType("SIGALERT"), "SIG Alert");

  const now = Date.now();
  const post = (type, hours, active) => ({ type, active, timestamp: new Date(now - hours * 3600000).toISOString() });
  const picked = selectHeadlines([post("MURDER", 1, false), post("Fatality", 2, true), post("SIG Alert", 5, true),
    post("SIG Alert", 13, false), post("MEDICAL", 1, true)], now);
  assert.deepEqual(picked.map((item) => item.type), ["SIG Alert", "Fatality", "MURDER"]);
});
