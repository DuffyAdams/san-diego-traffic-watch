import { writable } from "svelte/store";

const DEFAULT_LOCALE = "en-US";
const LOCALE_STORAGE_KEY = "trafficAppLocale";

export const locale = writable(DEFAULT_LOCALE);

let currentLocale = DEFAULT_LOCALE;
locale.subscribe((value) => {
  currentLocale = normalizeLocale(value);
  if (typeof document !== "undefined") {
    document.documentElement.lang = currentLocale;
    document.documentElement.dir = "ltr";
  }
});

const messages = {
  en: {
    app: {
      name: "San Diego Traffic Watch",
    },
    header: {
      brandTitle: "San Diego Watch",
      systemDiagnostics: "Stats",
      switchToLightMode: "Switch to light mode",
      switchToDarkMode: "Switch to dark mode",
      enableAccessibilityMode: "Enable accessibility mode",
      disableAccessibilityMode: "Disable accessibility mode",
    },
    filters: {
      all: "All",
      traffic: "Traffic",
      sdpd: "SDPD",
      sheriff: "Sheriff",
      fire: "Fire",
      map: "Map",
      selectedLabel: "Active filters",
      remove: ({ name }) => `Remove filter: ${name}`,
      clearAll: "Clear filters",
    },
    feed: {
      CHP: { title: "Traffic incidents", agency: "California Highway Patrol" },
      SDPD: { title: "Police incidents", agency: "San Diego Police Department" },
      SDSO: { title: "Sheriff incidents", agency: "San Diego County Sheriff" },
      SDFD: { title: "Fire and medical", agency: "San Diego Fire-Rescue" },
      updated: ({ time }) => `Updated ${time}`,
      updating: "Updating…",
      offline: "Offline",
    },
    table: {
      type: "Type",
      time: "Time",
      location: "Location",
      status: "Status",
    },
    search: {
      placeholder: "Search incidents...",
      ariaLabel: "Search incidents",
      clear: "Clear search",
    },
    view: {
      tableView: "Table view",
      cardView: "Card view",
      expandToCardView: "Expand to card view",
      condenseToTableView: "Condense to table view",
      cards: "Cards",
      table: "List",
    },
    actions: {
      like: "Like",
      comment: "Comment",
      share: "Share",
      send: "Send",
      dispatchDetails: "Dispatch details",
      showOnMap: "Show on map",
      showLocationOnMap: ({ location }) => `Show ${location} on map`,
      more: "More",
      less: "Less",
      reset: "Reset",
      resetTypeFilters: "Reset type filters",
      resetLocationFilters: "Reset location filters",
      closeComments: "Close comments",
      expandDescription: "More: expand description",
      collapseDescription: "Less: collapse description",
    },
    comments: {
      title: ({ count }) => (count ? `Comments (${formatNumber(count)})` : "Comments"),
      empty: "Be the first to comment.",
      placeholder: "Write a comment...",
      submitFailed: "Failed to submit comment.",
    },
    headlines: {
      title: "Headlines",
      label: "Important incidents",
      empty: "No major incidents right now",
      unavailable: "Headlines are unavailable right now",
      pause: "Pause headlines",
      play: "Play headlines",
    },
    merged: {
      patrol: "Also logged by Freeway Service Patrol",
      count: ({ count }) => `Combined from ${formatNumber(count)} dispatch records`,
    },
    commute: {
      title: ({ count }) => (count > 1 ? "My commutes" : "My commute"),
      agencies: ({ count }) => (count > 1 ? "All agencies, on your routes" : "All agencies, on your route"),
      add: "Add your commute",
      addAnother: "Add another commute",
      newTitle: "Add a commute",
      editTitle: "Edit commute",
      invitation: "See only what affects your drive",
      edit: ({ from, to }) => `Edit commute from ${from} to ${to}`,
      via: ({ roads, miles }) => `via ${roads} · ${formatNumber(miles)} mi`,
      miles: ({ miles }) => `${formatNumber(miles)} mi`,
      reverse: "Swap direction",
      reverseOne: ({ from, to }) => `Swap direction of ${from} to ${to}`,
      toggle: ({ from, to }) => `Show ${from} to ${to}`,
      mapGroup: "My commutes on the map",
      mapTo: ({ to }) => `To ${to}`,
      mapEmpty: ({ count }) => (count > 1 ? "Nothing active on your routes" : "Nothing active on your route"),
      close: "Close commute",
      from: "From",
      to: "To",
      fromHint: "Address or place",
      toHint: "Address or place",
      clear: ({ field }) => `Clear ${field}`,
      suggestions: ({ field }) => `${field} suggestions`,
      noPlace: "No match in San Diego County. Try a street address, cross streets or a ZIP code.",
      searchFailed: "Places can't be searched right now. Try again in a moment.",
      planning: "Finding routes…",
      noRoute: "No driving route between these places.",
      planFailed: "The route couldn't be found.",
      retry: "Try again",
      route: "Route",
      pickRoute: "Which way do you usually go?",
      privacy: "Saved on this device only. We use these places to find your route and never store them.",
      save: "Show my commute",
      remove: "Remove commute",
      clearTitle: ({ count }) => (count > 1 ? "Your routes look clear" : "Your route looks clear"),
      clearSubtitle: "No road incidents reported there in the last 24 hours.",
      showAll: "Show all traffic",
      reverseFailed: "The way back couldn't be found. Please try again.",
    },
    sigAlert: {
      explanation: "Lanes blocked 30+ minutes",
    },
    severity: {
      1: "Minor",
      2: "Low",
      3: "Moderate",
      4: "High",
      5: "Critical",
      label: ({ level }) => `${level} severity`,
    },
    status: {
      active: "Active",
      inactive: "Inactive",
      live: "Live",
      noData: "No data",
      highActivity: "High activity",
      insufficientHistory: "Building baseline",
      historyNeeded: "At least 3 matching hours from prior weeks are needed to compare activity.",
      activityComparison: ({ current, average, samples }) =>
        `Last hour: ${formatNumber(current)} incidents · Usual: ${formatNumber(average, { maximumFractionDigits: 1 })} · Based on ${formatNumber(samples)} matching hours from the past 8 weeks.`,
      elevatedIncidents: "Elevated incidents",
      lightIncidents: "Light incidents",
      nominal: "Typical activity",
      error: "Error",
    },
    diagnostics: {
      today: "Today",
      lastHour: "Last hour",
      active: "Active",
      total: "Total",
      timePeriod: "Time period",
      oneDay: "1 day",
      week: "Week",
      month: "Month",
      year: "Year",
      activity24Hours: "24-hour activity",
      current24Hours: "Current",
      previousWeek24Hours: "Last week",
      previousWeekUnavailable: "Last week unavailable",
      current7Days: "Current",
      current30Days: "Current",
      current12Months: "Current",
      previous7Days: "Previous",
      previous30Days: "Previous",
      previous12Months: "Previous",
      previousPeriodUnavailable: "Previous period unavailable",
      periodComparison: ({ time, current, previous, currentLabel, previousLabel }) =>
        `${time}: ${currentLabel}: ${formatNumber(current)} incidents; ${previousLabel}: ${formatNumber(previous)} incidents.`,
      activity7Days: "7-day activity",
      activity30Days: "30-day activity",
      yearlyActivity: "Yearly activity",
      byType: "By type",
      topLocations: "Top locations",
      noActivityData: "No activity data available.",
      incidentsCount: ({ count }) => `${formatNumber(count)} ${pluralize("incident", count)}`,
    },
    fallback: {
      recent: "Recent",
      descriptionUnavailable: "No description available",
      unknownLocation: "Unknown location",
      incidentType: "Incident",
      trafficIncident: "Traffic incident",
      noDataAvailable: "No data available.",
      notAvailable: "N/A",
      error: "Error",
    },
    state: {
      loadingMap: "Loading map...",
      mapUnavailable: "Map preview unavailable",
      noIncidentsTitle: "No incidents to display at the moment.",
      noIncidentsSubtitle: "Check back soon for updates.",
      noSearchTitle: "No incidents match your search.",
      noSearchSubtitle: "Try adjusting your query or loading more posts.",
      moreIncidentsAvailable: "Load more",
      loadingMore: "Loading…",
      noFilteredTitle: "No incidents match these filters.",
      noFilteredSubtitle: "Clear the filters to see everything from this source.",
      loadMoreFailed: "Couldn't load more incidents. Tap to try again.",
      loadIncidentsUnavailable: "Unable to load incidents at this time.",
      mapLoadFailed: "The map couldn't load. Check your connection and reload the page.",
    },
    share: {
      title: "Share incident",
      close: "Close share preview",
      preparing: "Preparing card image…",
      previewAlt: ({ location }) => `Incident card at ${location}`,
      download: "Download image",
      imageFailed: "Could not create the card image. You can still share the incident text and link.",
      shareFailed: "Could not share the incident. Please try again.",
      incidentSummary: ({ description, location }) =>
        `${description} - Location: ${location}. Check out more traffic incidents at San Diego Traffic Watch.`,
    },
    toast: {
      offline: "You are offline. Some features may not work.",
      connectionRestored: "Connection restored.",
      failedLoadIncidents: "Failed to load incidents. Please check your connection and try again.",
      invalidIncidentData: "Received invalid data from server.",
      failedLoadIncidentStats: "Failed to load incident statistics.",
      viewUnavailable: "Table view couldn't load. Showing cards instead.",
      failedLikePost: "Couldn't save your like. Please try again.",
      failedUnlikePost: "Couldn't remove your like. Please try again.",
      commentLimitReached: "You can leave up to 2 comments per incident.",
      commentAdded: "Comment added.",
      failedSubmitComment: "Failed to submit comment. Please try again.",
      newIncidents: ({ count }) => `${formatNumber(count)} new ${pluralize("incident", count)}`,
    },
  },
};

function normalizeLocale(value) {
  if (!value || typeof value !== "string") return DEFAULT_LOCALE;
  try {
    return Intl.getCanonicalLocales(value)[0] || DEFAULT_LOCALE;
  } catch {
    return DEFAULT_LOCALE;
  }
}

function resolveMessages(value) {
  const normalized = normalizeLocale(value);
  const base = normalized.split("-")[0];
  return messages[normalized] || messages[base] || messages.en;
}

function getCurrentMessages() {
  return resolveMessages(currentLocale);
}

function lookupMessage(dictionary, key) {
  return key.split(".").reduce((acc, segment) => {
    if (acc && typeof acc === "object" && segment in acc) {
      return acc[segment];
    }
    return undefined;
  }, dictionary);
}

function interpolate(template, values) {
  return template.replace(/\{(\w+)\}/g, (_, key) => String(values[key] ?? ""));
}

function pluralize(singular, count, plural = `${singular}s`) {
  return Math.abs(Number(count)) === 1 ? singular : plural;
}

// The API stores San Diego wall-clock times without an offset. Reading them with
// `new Date()` used the visitor's own time zone, so anyone outside Pacific time
// saw incidents hours off, and older Safari rejected the format entirely.
export const APP_TIME_ZONE = "America/Los_Angeles";
const ZONELESS_TIMESTAMP = /^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?$/;
const parsedTimestamps = new Map();

function pacificOffset(time) {
  const parts = Object.fromEntries(
    getFormatter("DateTimeFormat", {
      timeZone: APP_TIME_ZONE, hourCycle: "h23", numberingSystem: "latn", calendar: "gregory",
      year: "numeric", month: "numeric", day: "numeric",
      hour: "numeric", minute: "numeric", second: "numeric",
    }).formatToParts(time).map(({ type, value }) => [type, Number(value)]),
  );
  return Date.UTC(parts.year, parts.month - 1, parts.day, parts.hour, parts.minute, parts.second) - time;
}

function parseTime(value) {
  const match = ZONELESS_TIMESTAMP.exec(value);
  if (!match) return new Date(value).getTime();
  const [year, month, day, hour, minute, second = 0] = match.slice(1).map((part) => Number(part ?? 0));
  const wallClock = Date.UTC(year, month - 1, day, hour, minute, second);
  // The second pass settles times near a daylight-saving change.
  const estimate = wallClock - pacificOffset(wallClock);
  return wallClock - pacificOffset(estimate);
}

/** Parse an API timestamp; returns null when it is missing or malformed. */
export function toDate(value) {
  if (value instanceof Date) return Number.isNaN(value.getTime()) ? null : value;
  if (!value) return null;
  if (typeof value !== "string") return toDate(new Date(value));
  if (!parsedTimestamps.has(value)) {
    if (parsedTimestamps.size >= 1000) parsedTimestamps.delete(parsedTimestamps.keys().next().value);
    parsedTimestamps.set(value, parseTime(value));
  }
  const time = parsedTimestamps.get(value);
  return Number.isNaN(time) ? null : new Date(time);
}

/** Milliseconds for sorting; unknown times sort last in newest-first lists. */
export function timestampValue(value) {
  return toDate(value)?.getTime() ?? 0;
}

export function initializeLocale(preferredLocale) {
  const detected = preferredLocale || (typeof window !== "undefined"
    ? localStorage.getItem(LOCALE_STORAGE_KEY) || navigator.languages?.find(Boolean) || navigator.language
    : DEFAULT_LOCALE);
  const nextLocale = normalizeLocale(detected);
  locale.set(nextLocale);
  if (typeof window !== "undefined") {
    localStorage.setItem(LOCALE_STORAGE_KEY, nextLocale);
  }
  return nextLocale;
}

export function t(key, values = {}) {
  const entry =
    lookupMessage(getCurrentMessages(), key) ??
    lookupMessage(messages.en, key) ??
    key;

  if (typeof entry === "function") {
    return entry(values);
  }

  return interpolate(String(entry), values);
}

const formatters = new Map();

function getFormatter(kind, options) {
  const key = JSON.stringify([currentLocale, kind, options]);
  if (!formatters.has(key)) {
    if (formatters.size >= 64) formatters.delete(formatters.keys().next().value);
    formatters.set(key, new Intl[kind](currentLocale, options));
  }
  return formatters.get(key);
}

export function formatDateTime(value, options = {}) {
  const date = toDate(value);
  if (!date) return "";
  return getFormatter("DateTimeFormat", { timeZone: APP_TIME_ZONE, ...options }).format(date);
}

export function formatNumber(value, options = {}) {
  const numericValue = Number(value ?? 0);
  return getFormatter("NumberFormat", options).format(
    Number.isFinite(numericValue) ? numericValue : 0,
  );
}

export function formatRelativeTimeFromNow(value, options = {}) {
  const date = toDate(value);
  if (!date) return t("fallback.recent");

  const diffSeconds = Math.round((date.getTime() - (options.now ?? Date.now())) / 1000);
  const absSeconds = Math.abs(diffSeconds);
  const formatter = getFormatter("RelativeTimeFormat", {
    numeric: options.numeric || "auto",
    style: options.style || "short",
  });

  if (absSeconds < 60) return formatter.format(diffSeconds, "second");
  const diffMinutes = Math.round(diffSeconds / 60);
  if (Math.abs(diffMinutes) < 60) return formatter.format(diffMinutes, "minute");
  const diffHours = Math.round(diffMinutes / 60);
  if (Math.abs(diffHours) < 24) return formatter.format(diffHours, "hour");
  const diffDays = Math.round(diffHours / 24);
  if (Math.abs(diffDays) < 7) return formatter.format(diffDays, "day");

  return formatDateTime(date, {
    month: "short",
    day: "numeric",
  });
}

/** San Diego calendar day as YYYY-MM-DD. */
export function formatDateKey(value) {
  const date = toDate(value);
  if (!date) return "";
  return new Date(date.getTime() + pacificOffset(Math.floor(date.getTime() / 1000) * 1000))
    .toISOString().slice(0, 10);
}

export function compareText(a, b) {
  return getFormatter("Collator", {
    numeric: true,
    sensitivity: "base",
  }).compare(a ?? "", b ?? "");
}
