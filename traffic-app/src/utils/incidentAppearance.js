// One place decides how an incident type looks and reads, so the feed, list,
// map and statistics cannot drift apart.

/** Colors hold at least 3:1 against both the white glyph and either theme's surface. */
const CATEGORY_COLORS = {
  collision: "#d70015",
  fire: "#d14000",
  medical: "#d30f45",
  hazard: "#b86a00",
  closure: "#5e5ce6",
  police: "#0a6fe0",
  animal: "#8a6a45",
  roadwork: "#6c6c70",
  other: "#6c6c70",
};

// First match wins. Agencies vary case and add suffixes ("Traffic Accident (L1)"),
// so match on words rather than exact strings.
const CATEGORY_PATTERNS = [
  ["collision", /sig ?alert|collision|accident|crash|hit ?(and|&|\/) ?run|spin ?out|fatality|wrong way/i],
  ["fire", /fire(?!arm|work)|smoke|explosion|^structure/i],
  ["medical", /medical|rescue|injur|overdose|cardiac/i],
  ["closure", /closure|traffic break|traffic control/i],
  ["animal", /animal/i],
  ["roadwork", /construction|maintenance|caltrans|assist ct|signals/i],
  ["hazard", /hazard|debris|road conditions|aircraft|jumper/i],
  ["police", /police|murder|homicide|firearm|weapon|shooting|pursuit|theft|robbery|burglary|battery|assault|vandalism|disturb|prisoner|suicide|mental|death|alarm|abandoned|suspicious|trespass/i],
];

export function incidentCategory(type) {
  return CATEGORY_PATTERNS.find(([, pattern]) => pattern.test(type || ""))?.[0] ?? "other";
}

export function incidentColor(type) {
  return CATEGORY_COLORS[incidentCategory(type)];
}

const SOURCE_COLORS = { CHP: "#b86a00", SDPD: "#0a6fe0", SDSO: "#0e7c86", SDFD: "#d70015" };

/** Map markers and their filter buttons are colored by agency. */
export function sourceColor(source) {
  return SOURCE_COLORS[source] || CATEGORY_COLORS.other;
}

const ACRONYMS = /\b(sig|chp|sdpd|sdfd|sdso|dui|ct|fwy|ems|l1|l2)\b/gi;

const SMALL_WORDS = /(?!^)\b(a|and|from|in|no|of|on|or|the|to|with|w)\b/gi;

/** Some agencies send ALL CAPS; match the title case the others already use. */
export function formatIncidentType(type) {
  // CHP writes "SIG Alert", San Diego Police "SIGALERT".
  if (isSigAlert(type)) return type.replace(/^sig ?alert/i, "SIG Alert");
  if (!type || type !== type.toUpperCase()) return type || "";
  return type
    .toLowerCase()
    .replace(/(^|[^a-z0-9'])([a-z])/g, (_, before, letter) => before + letter.toUpperCase())
    .replace(SMALL_WORDS, (word) => word.toLowerCase())
    .replace(ACRONYMS, (word) => word.toUpperCase());
}

export function isSigAlert(type) {
  return /^sig ?alert/i.test(type || "");
}

/** The area, when it adds something the location does not already say. */
export function incidentArea(incident) {
  const area = (incident.neighborhood || "").trim();
  if (!area || area.toUpperCase() === "N/A") return "";
  return (incident.location || "").toLowerCase().includes(area.toLowerCase()) ? "" : area;
}
