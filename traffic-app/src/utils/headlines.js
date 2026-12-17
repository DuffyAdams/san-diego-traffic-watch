// Picks the incidents worth announcing across every agency.
import { isSigAlert } from "./incidentAppearance.js";
import { timestampValue } from "./i18n.js";

// Exact type names as the agencies send them, because the API matches types
// exactly. It reads at most 25 type filters per request, so this list is full:
// replace an entry instead of adding one.
export const HEADLINE_TYPES = [
  // CHP
  "SIG Alert",
  "Fatality",
  "Wrong Way Driver",
  "CLOSURE of a Road",
  "Roadway Flooding",
  "Aircraft Emergency",
  "Missing/Abducted Child",
  // San Diego Fire-Rescue
  "Structure Fire - Comm / Apt",
  "Structure Residential",
  "Structure High/Wide Rise",
  "Vegetation Fire",
  "Vehicle Fire Freeway",
  "HazMat",
  // San Diego Police
  "SIGALERT",
  "EXPLOSION",
  "DISCHARGING FIREARMS",
  "MURDER",
  "TRAFFIC PURSUIT",
  "AIRPLANE CRASH",
  // San Diego County Sheriff
  "246 - SHOOTING AT A DWELLING OR OCCUPIED VEHICLE",
  "116 - DISCHARGE OF A FIREARM",
  "187 - HOMICIDE",
  "EXPLO - EXPLOSION",
  "1089D - EXPLOSIVE DEVICE",
  "TP - TRAFFIC PURSUIT",
];

const headlineTypes = new Set(HEADLINE_TYPES);
const MAX_HEADLINES = 12;
const HOUR = 60 * 60 * 1000;

const rank = (post) => (post.active ? (isSigAlert(post.type) ? 2 : 1) : 0);

/**
 * Ongoing SIG Alerts first, then other ongoing incidents, then recent ones.
 *
 * @template {{ type: string, active: boolean, timestamp: string }} T
 * @param {T[]} posts
 * @param {number} [now]
 * @returns {T[]}
 */
export function selectHeadlines(posts, now = Date.now()) {
  return posts
    .filter((post) => headlineTypes.has(post.type) &&
      now - timestampValue(post.timestamp) < (post.active ? 24 : 12) * HOUR)
    .sort((a, b) => rank(b) - rank(a) || timestampValue(b.timestamp) - timestampValue(a.timestamp))
    .slice(0, MAX_HEADLINES);
}

/** Headlines have no room for the sheriff's radio codes ("116 - DISCHARGE OF A FIREARM"). */
export function withoutRadioCode(type) {
  return (type || "").replace(/^[A-Z0-9]+ - (?=\S)/, "");
}
