<script>
  import { onMount } from "svelte";
  import SearchX from "lucide-svelte/icons/search-x";
  import CircleCheck from "lucide-svelte/icons/circle-check";
  import Inbox from "lucide-svelte/icons/inbox";
  import WifiOff from "lucide-svelte/icons/wifi-off";
  import { fade } from "./utils/motion.js";
  import { expandPanel } from "./utils/expandPanel.js";
  import { pageVisible } from "./stores/pageActivity.js";

  // Import components
  import Header from "./components/ui/Header.svelte";
  import HeadlineTicker from "./components/feed/HeadlineTicker.svelte";
  import CommuteBar from "./components/commute/CommuteBar.svelte";
  import ActiveFilters from "./components/feed/ActiveFilters.svelte";
  import SkeletonCard from "./components/feed/SkeletonCard.svelte";
  import PostCard from "./components/feed/PostCard.svelte";
  import ShareDialog from "./components/feed/ShareDialog.svelte";
  import ToastContainer from "./components/ui/ToastContainer.svelte";
  import ViewToggle from "./components/ui/ViewToggle.svelte";
  import SourceTabs from "./components/ui/SourceTabs.svelte";
  import SearchBar from "./components/ui/SearchBar.svelte";

  // Import utilities
  import {
    generateRandomUsername,
    debounce,
    formatTimeOnly,
    retryWithBackoff,
  } from "./utils/helpers.js";

  // Import stores
  import { addToast, mapPanTo, removeToast } from "./stores/appStore.js";
  import { compareText, t, timestampValue } from "./utils/i18n.js";
  import { getCachedEntry, setCachedEntry } from "./utils/cache.js";
  import { buildIncidentsUrl, buildStatsUrl } from "./utils/apiUrls.js";
  import { buildPostFromIncident, fuzzyMatch, reconcileIncidents } from "./utils/incidents.js";
  import { formatIncidentType, isSigAlert } from "./utils/incidentAppearance.js";
  import { HEADLINE_TYPES, selectHeadlines } from "./utils/headlines.js";
  import { commuteHeaders, findRoutes, loadCommutes, putCommute, returnRoute, saveCommutes } from "./utils/commute.js";
  import { loadMapLibraries } from "./utils/mapRuntime.js";
  import { lazyComponent } from "./utils/lazyComponent.js";

  /**
   * @typedef {Object} PostComment
   * @property {string} [id]
   * @property {string} username
   * @property {string} comment
   * @property {string} timestamp
   */

  /**
   * @typedef {Object} Incident
   * @property {string} [incident_no]
   * @property {string} [timestamp]
   * @property {string[]} [Details]
   * @property {{ incident_no: string, timestamp: string, type: string, patrol: boolean }[]} [duplicates]
   * @property {string} [description]
   * @property {string} [location]
   * @property {string} [neighborhood]
   * @property {number | null} [latitude]
   * @property {number | null} [longitude]
   * @property {string} [map_filename]
   * @property {number} [likes]
   * @property {PostComment[]} [comments]
   * @property {string} [type]
   * @property {boolean} [active]
   * @property {number | null} [severity]
   * @property {boolean} [liked_by_user]
   * @property {string} [compositeId]
   */

  /**
   * @typedef {Object} Post
   * @property {string} id
   * @property {string} compositeId
   * @property {string[]} details
   * @property {string} timestamp
   * @property {string} time
   * @property {string} description
   * @property {boolean} showFullDescription
   * @property {string} location
   * @property {string} neighborhood
   * @property {number | null} latitude
   * @property {number | null} longitude
   * @property {string} image
   * @property {number} likes
   * @property {PostComment[]} comments
   * @property {string} newComment
   * @property {boolean} showComments
   * @property {string} type
   * @property {"idle" | "submitting" | "failed"} commentStatus
   * @property {"idle" | "pending" | "failed"} likeStatus
   * @property {boolean} active
   * @property {number | null} severity
   * @property {boolean} likedByUser
   */

  /**
   * @typedef {Object} IncidentStatsResponse
   * @property {number} eventsToday
   * @property {number} eventsLastHour
   * @property {number} eventsActive
   * @property {number} totalIncidents
   * @property {Record<string, number>} incidentsByType
   * @property {Record<string, number>} topLocations
   * @property {number[]} [hourlyData]
   * @property {number[] | null} [previousWeekHourlyData]
   * @property {number[] | null} [previousPeriodData]
   * @property {number} [historicalCurrentHourAverage]
   * @property {number} [historicalHourSampleCount]
   * @property {string} [generatedAt]
   */

  /**
   * @typedef {Object} StatsCacheEntry
   * @property {IncidentStatsResponse} data
   * @property {number} timestamp
   */

  /**
   * @typedef {Object} ApiCacheEntry
   * @property {Incident[]} data
   * @property {number} timestamp
   */

  /**
   * @typedef {Object} LikeResponse
   * @property {number} likes
   * @property {boolean} liked_by_user
   */

  /**
   * @typedef {Object} CommentResponse
   * @property {PostComment[]} comments
   */

  /** @typedef {CustomEvent<{ postId: string }>} PostIdEvent */
  /** @typedef {CustomEvent<{ post: Post, elements: HTMLElement[] }>} PostShareEvent */
  /** @typedef {CustomEvent<string>} StringDetailEvent */

  // State variables
  /** @type {Post[]} */
  let posts = [];
  /** @type {{ post: Post, elements: HTMLElement[] } | null} */
  let shareRequest = null;
  let animateFeedEntrance = true;
  let darkMode = true;
  let accessibilityMode = false;
  let currentUsername = "";
  let postsPerPage = 15;
  /** @type {HTMLDivElement | null} */
  let scrollContainer = null;
  /** @type {string | null} */
  let lastCursor = null;
  /** @type {Set<string>} */
  let selectedTypes = new Set();
  /** @type {Set<string>} */
  let selectedLocations = new Set();
  let condensedView = false;
  /** @type {string | null} */
  let expandedPostId = null;
  let eventsToday = 0;
  let eventsLastHour = 0;
  let eventsActive = 0;
  let totalIncidents = 0;
  /** @type {Record<string, number>} */
  let incidentsByType = {};
  /** @type {Record<string, number>} */
  let topLocations = {};
  let showEventCounters = false;
  let timeFilter = "day";
  let searchQuery = "";
  let searchExpanded = false;
  let suspendFeedMiniMaps = false;
  let miniMapSuspendScrollTop = 0;
  /** @type {Set<string>} */
  let seenCompositeKeys = new Set();
  const mapTab = lazyComponent(() => import("./components/map/MapTab.svelte"));
  const statsPanel = lazyComponent(() => import("./components/stats/StatsPanel.svelte"));
  const commuteSheet = lazyComponent(() => import("./components/commute/CommuteSheet.svelte"));
  const postTable = lazyComponent(() => import("./components/feed/PostTable.svelte"));
  let mapResourcesPreloadPromise = null;

  // ── Feed lifecycle ──────────────────────────────────────────────────────
  // Two explicit state machines replace the old loading / hasLoadedFeed /
  // feedError / loadingMore / allPostsLoaded / currentPage flags, whose
  // combinations allowed states the UI could not render correctly.
  //
  // feedStatus: the request that replaces the whole feed (first load,
  // source or filter change, retry).
  //
  //   idle ──request──▶ loading ──ok──▶ ready ──request──▶ refreshing ──ok──▶ ready
  //                        └──────fail──────▶ failed ◀──fail── refreshing
  //                                    failed ──request──▶ retrying ──ok──▶ ready
  //
  // Cancelling (opening the map) returns to the state the request started in.
  //
  // pageStatus: appending the next cursor page. It changes only while the feed is ready.
  //
  //   idle ──loadMore──▶ loading ──ok──▶ idle | end
  //                         └──fail──▶ failed ──explicit retry──▶ loading
  //
  // A failed page does not retry on every scroll event; the user taps to retry.
  /** @typedef {"idle" | "loading" | "ready" | "refreshing" | "failed" | "retrying"} FeedStatus */
  /** @typedef {"idle" | "loading" | "failed" | "end"} PageStatus */
  /** @type {Record<FeedStatus, FeedStatus>} */
  const FEED_ON_REQUEST = {
    idle: "loading",
    loading: "loading",
    ready: "refreshing",
    refreshing: "refreshing",
    failed: "retrying",
    retrying: "retrying",
  };
  /** @type {Partial<Record<FeedStatus, FeedStatus>>} */
  const FEED_ON_CANCEL = { loading: "idle", refreshing: "ready", retrying: "failed" };

  /** @type {FeedStatus} */
  let feedStatus = "idle";
  /** @type {PageStatus} */
  let pageStatus = "idle";

  /** @param {FeedStatus} status */
  function isFeedBusy(status) {
    return status === "loading" || status === "refreshing" || status === "retrying";
  }
  const ACCESSIBILITY_MODE_STORAGE_KEY = "accessibilityMode";

  /** When the incidents on screen were last confirmed with the server. @type {Date | null} */
  let lastUpdated = null;

  $: feedSummary = connectivity === "offline"
    ? t("feed.offline")
    : isFeedBusy(feedStatus)
      ? t("feed.updating")
      : lastUpdated && feedStatus === "ready"
        ? t("feed.updated", { time: formatTimeOnly(lastUpdated) })
        : "";
  $: hasFilters = selectedTypes.size > 0 || selectedLocations.size > 0;

  // ── Commute ─────────────────────────────────────────────────────────────
  // Saved routes that are on turn the Traffic tab into every agency's road
  // incidents on any of them.
  // The other tabs keep showing one agency across the county.
  const COMMUTE_PAGE_SIZE = 50;
  /** @typedef {import("./utils/commute.js").Commute} Commute */
  let commutes = loadCommutes();
  /** The open sheet edits one commute, or adds one when it has none. @type {{ commute: Commute | null } | null} */
  let commuteSheetFor = null;
  /** @type {number | null} */
  let reversingCommuteId = null;

  $: commutesShown = activeSource === "CHP" ? commutes.filter((commute) => commute.on).length : 0;

  /** @param {Commute[]} next */
  function setCommutes(next) {
    const before = commuteHeaders(commutes)["X-Commute"];
    commutes = next;
    saveCommutes(next);
    // Changing a commute that is off leaves the feed as it is.
    if (activeSource !== "CHP" || commuteHeaders(next)["X-Commute"] === before) return;
    selectedTypes = new Set();
    selectedLocations = new Set();
    fetchIncidents();
  }

  /** @param {Commute} commute */
  const toggleCommute = (commute) => setCommutes(putCommute(commutes, { ...commute, on: !commute.on }, commute.id));

  /** @param {Commute | null} commute */
  function openCommuteSheet(commute) {
    commuteSheetFor = { commute };
    void commuteSheet.load().then((component) => {
      if (component) return;
      commuteSheetFor = null;
      addToast(t("toast.viewUnavailable"), "error");
    });
  }

  /** Close the sheet and apply its change to the commute it was opened for. @param {(id?: number) => Commute[]} change */
  function closeCommuteSheet(change) {
    const id = commuteSheetFor?.commute?.id;
    commuteSheetFor = null;
    setCommutes(change(id));
  }

  /** @param {Commute} commute */
  async function reverseCommute(commute) {
    if (reversingCommuteId !== null) return;
    const { id, from, to, roads } = commute;
    reversingCommuteId = id;
    try {
      const routes = await findRoutes(to, from);
      if (routes.length === 0) throw new Error("No return route");
      // It may have been switched, edited or removed while the way back was looked up.
      const current = commutes.find((saved) => saved.id === id);
      if (current?.from === from && current.to === to) {
        setCommutes(putCommute(commutes, { from: to, to: from, on: current.on, ...returnRoute(routes, roads) }, id));
      }
    } catch (err) {
      console.error("Error reversing commute:", err);
      addToast(t("commute.reverseFailed"), "error");
    } finally {
      reversingCommuteId = null;
    }
  }

  /** The request for one page of whichever feed is open. @param {string | null} [cursor] */
  function feedRequest(cursor = null) {
    const headers = activeSource === "CHP" ? commuteHeaders(commutes) : {};
    const onCommute = "X-Commute" in headers;
    const limit = onCommute ? COMMUTE_PAGE_SIZE : postsPerPage;
    const url = buildIncidentsUrl({
      limit,
      cursor,
      types: selectedTypes,
      locations: selectedLocations,
      source: onCommute ? "all" : activeSource,
    });
    return { url, headers, limit, key: `${url} ${headers["X-Commute"] ?? ""}` };
  }

  /** @type {Post[]} */
  let displayPosts = [];
  $: displayPosts = leadWithSigAlerts(searchQuery
      ? posts.filter((p) => {
          const searchSpace = `${p.description} ${p.location} ${p.type || ""} ${formatIncidentType(p.type)} ${p.neighborhood || ""} ${p.id}`;
          return fuzzyMatch(searchQuery.trim(), searchSpace);
      })
      : posts, commutesShown > 0);

  // SIG Alerts outlast dozens of smaller incidents, so ongoing ones stay on top.
  // On a commute, whatever is still going on comes before what has cleared.
  /** @param {Post[]} list @param {boolean} ongoingFirst */
  function leadWithSigAlerts(list, ongoingFirst) {
    /** @param {Post} post */
    const rank = (post) => (!post.active ? 0 : isSigAlert(post.type) ? 2 : ongoingFirst ? 1 : 0);
    return list.some(rank) ? [...list].sort((a, b) => rank(b) - rank(a)) : list;
  }

  // ── Headlines ───────────────────────────────────────────────────────────
  // The most important incidents from every agency, whichever feed is open.
  const HEADLINES_URL = buildIncidentsUrl({ limit: 30, types: HEADLINE_TYPES });
  /** @type {Post[]} */
  let headlines = [];
  /** @type {"loading" | "ready" | "failed"} */
  let headlineStatus = "loading";
  /** @type {Incident[]} */
  let headlineIncidents = [];

  async function fetchHeadlines() {
    try {
      const res = await fetch(HEADLINES_URL);
      if (!res.ok) throw new Error(`Failed to fetch headlines: ${res.status}`);
      const incidents = await res.json();
      if (!Array.isArray(incidents)) throw new Error("Invalid headlines data: expected array");
      headlineIncidents = incidents;
      headlines = selectHeadlines(incidents.map((incident) => buildPostFromIncident(incident)));
      headlineStatus = "ready";
      syncSigAlerts();
    } catch (err) {
      // Headlines already on screen stay; the next refresh tries again.
      if (headlines.length === 0) headlineStatus = "failed";
      console.warn("Headlines could not be loaded", err);
    }
  }

  // An ongoing SIG Alert can be older than the first page of the feed: add it, and
  // notice when it ends. Everything else about a post on screen (likes, comments)
  // belongs to the feed refresh, which knows about writes in flight.
  function syncSigAlerts() {
    // A commute feed only gets the SIG Alerts on its route, which it already has.
    if (feedStatus !== "ready" || hasFilters || commutesShown) return;
    const sigAlerts = headlineIncidents.filter((incident) =>
      incident.source === activeSource && isSigAlert(incident.type));
    const ended = new Set(sigAlerts.filter((incident) => !incident.active).map((incident) => incident.incident_no));
    if (posts.some((post) => post.active && ended.has(post.id))) {
      posts = posts.map((post) => post.active && ended.has(post.id) ? { ...post, active: false } : post);
    }

    const shown = new Set(posts.map((post) => post.id));
    const result = reconcileIncidents(posts, sigAlerts.filter((incident) =>
      incident.active && !shown.has(incident.incident_no)));
    posts = result.posts;
    for (const post of result.additions) {
      seenCompositeKeys.add(`${post.id}-${post.timestamp}-${post.location}`);
    }
  }

  /** @type {number[]} */
  let hourlyData = [];
  let previousPeriodData = null;
  let historicalCurrentHourAverage = null;
  let historicalHourSampleCount = 0;
  let statsReferenceTime = "";
  // The stats on screen describe one period and source; the selected filter can
  // run ahead of them while a request is in flight. Tracking the committed key
  // keeps the chart from reshaping old buckets under a new period's labels.
  let statsPeriod = "day";
  let statsDataKey = "";

  // Data Source Management
  let activeSource = "CHP"; // 'CHP', 'SDPD', 'SDSO', 'SDFD', 'map'

  /**
   * @param {string} source
   */
  function setSourceFilter(source) {
    if (activeSource === source) return;
    stopUpdateRequest();
    activeSource = source;
    window.scrollTo({ top: 0, behavior: "instant" });
    if (source === "map") {
      cancelFeedRequest();
      stopStatsRequest();
      void mapTab.load();
      void preloadMapResources();
      return;
    }
    // Types and places come from one agency's statistics. Carried over to another
    // source they usually matched nothing and left an unexplained empty feed.
    selectedTypes = new Set();
    selectedLocations = new Set();
    expandedPostId = null;
    fetchIncidents();
    if (shouldFetchStats()) fetchIncidentStats();
  }

  function preloadMapResources() {
    if (!mapResourcesPreloadPromise) {
      mapResourcesPreloadPromise = loadMapLibraries().catch((error) => {
        mapResourcesPreloadPromise = null;
        console.warn("Map resources could not be preloaded", error);
      });
    }
    return mapResourcesPreloadPromise;
  }

  function loadStatsPanel() {
    void statsPanel.load().then((component) => {
      if (!component) addToast(t("toast.failedLoadIncidentStats"), "error");
    });
  }

  function loadPostTable() {
    void postTable.load().then((component) => {
      if (component) return;
      // Fall back to cards rather than an empty feed.
      condensedView = false;
      addToast(t("toast.viewUnavailable"), "error");
    });
  }

  // ── Connectivity ────────────────────────────────────────────────────────
  //   unknown ──▶ online ⇄ offline
  // The offline toast stays until the connection returns, then is removed.
  /** @type {"unknown" | "online" | "offline"} */
  let connectivity = "unknown";
  /** @type {number | null} */
  let offlineToastId = null;

  function updateOnlineStatus() {
    const previous = connectivity;
    const next = navigator.onLine ? "online" : "offline";
    if (next === previous) return;
    connectivity = next;

    if (next === "offline") {
      if (previous === "online" && offlineToastId === null) {
        offlineToastId = addToast(t("toast.offline"), "warning", 0);
      }
      // Starting offline: show the retryable error instead of skeletons that never resolve.
      if (previous === "unknown" && feedStatus === "idle") {
        feedStatus = "failed";
        pageStatus = "end";
      }
      return;
    }

    if (offlineToastId !== null) {
      removeToast(offlineToastId);
      offlineToastId = null;
    }
    if (previous === "offline") addToast(t("toast.connectionRestored"), "success");
    if (activeSource !== "map") {
      if (feedStatus === "idle" || feedStatus === "failed") fetchIncidents();
      else if (feedStatus === "ready" && previous === "offline") checkForUpdates();
    }
    if (shouldFetchStats()) fetchIncidentStats();
  }

  // Caching and cancellation
  const API_CACHE_TTL_MS = 15000;
  const STATS_CACHE_TTL_MS = 30000;
  const MAX_API_CACHE_ENTRIES = 30;
  const MAX_STATS_CACHE_ENTRIES = 12;

  /** @type {Map<string, ApiCacheEntry>} */
  let apiCache = new Map();
  /** @type {AbortController | null} */
  let currentController = null;
  /** @type {Map<string, StatsCacheEntry>} */
  let statsCache = new Map();
  /** @type {AbortController | null} */
  let statsController = null;
  let currentRequestId = 0;
  let currentStatsRequestId = 0;
  let updateController = null;

  function stopUpdateRequest() {
    updateController?.abort();
    updateController = null;
  }

  function clearIncidentCaches() {
    stopUpdateRequest();
    apiCache.clear();
  }

  function clearAllClientCaches() {
    apiCache.clear();
    statsCache.clear();
  }

  function shouldFetchStats() {
    return showEventCounters && activeSource !== "map";
  }

  function stopStatsRequest() {
    if (!statsController) return;
    currentStatsRequestId++;
    statsController.abort();
    statsController = null;
  }

  function suspendMiniMapsUntilScroll() {
    suspendFeedMiniMaps = true;
    miniMapSuspendScrollTop =
      window.scrollY || document.documentElement.scrollTop || 0;
  }

  // Touch/swipe handling
  let touchStartX = 0;
  let touchEndX = 0;
  let touchStartY = 0;
  let touchEndY = 0;
  // idle ──touchstart──▶ tracking ⇄ swiping (horizontal intent shown)
  //   tracking | swiping ──touchend / touchcancel / second finger──▶ idle
  /** @type {"idle" | "tracking" | "swiping"} */
  let swipePhase = "idle";
  let swipeDirection = "";
  let swipeThreshold = 80;
  let verticalThreshold = 50;
  let suppressAutoLoadUntilScroll = false;
  let autoLoadUnlockScrollTop = 0;

  function pauseAutoLoadUntilUserScroll() {
    suppressAutoLoadUntilScroll = true;
    autoLoadUnlockScrollTop =
      window.scrollY || document.documentElement.scrollTop || 0;
  }

  function setCondensedView(nextView) {
    if (condensedView === nextView) return;
    condensedView = nextView;
    if (nextView) loadPostTable();
    pauseAutoLoadUntilUserScroll();
    if (showEventCounters) {
      showEventCounters = false;
      stopStatsRequest();
      suspendMiniMapsUntilScroll();
    }
  }

  function applyUserPreferences() {
    document.body.classList.toggle("dark-mode", darkMode);
    document.querySelector('meta[name="theme-color"]')?.setAttribute("content", darkMode ? "#161618" : "#fafafc");
    document.body.classList.toggle("accessibility-mode", accessibilityMode);
  }

  function toggleDarkMode() {
    darkMode = !darkMode;
    applyUserPreferences();
    localStorage.setItem("darkMode", darkMode.toString());
  }

  function toggleAccessibilityMode() {
    accessibilityMode = !accessibilityMode;
    applyUserPreferences();
    localStorage.setItem(ACCESSIBILITY_MODE_STORAGE_KEY, accessibilityMode.toString());
  }

  function toggleEventCounters() {
    showEventCounters = !showEventCounters;
    if (showEventCounters) loadStatsPanel();
    if (shouldFetchStats()) {
      fetchIncidentStats();
    } else {
      stopStatsRequest();
    }
  }

  /**
   * @param {string} newFilter
   */
  function setTimeFilter(newFilter) {
    timeFilter = newFilter;
    // Don't destroy chart here to prevent flashing
    // statsCache = {}; // Removed to preserve cache
    fetchIncidentStats();
  }

  /**
   * @param {string} type
   */
  function filterByType(type) {
    if (selectedTypes.has(type)) {
      selectedTypes.delete(type);
    } else {
      selectedTypes.add(type);
    }
    selectedTypes = new Set(selectedTypes); // Trigger reactivity
    fetchIncidents();
  }

  /**
   * @param {string} location
   */
  function filterByLocation(location) {
    if (selectedLocations.has(location)) {
      selectedLocations.delete(location);
    } else {
      selectedLocations.add(location);
    }
    selectedLocations = new Set(selectedLocations); // Trigger reactivity
    fetchIncidents();
  }

  function resetTypeFilters() {
    selectedTypes = new Set();
    fetchIncidents();
  }

  function resetLocationFilters() {
    selectedLocations = new Set();
    fetchIncidents();
  }

  function clearFilters() {
    selectedTypes = new Set();
    selectedLocations = new Set();
    fetchIncidents();
  }

  /**
   * Replace the feed, or append the next cursor page.
   *
   * @param {{ append?: boolean, silent?: boolean }} [options]
   *   `silent` suppresses the error toast for background recovery attempts.
   */
  async function fetchIncidents({ append = false, silent = false } = {}) {
    stopUpdateRequest();
    const requestId = ++currentRequestId;
    currentController?.abort();
    const controller = new AbortController();
    currentController = controller;
    const signal = controller.signal;

    if (append) {
      animateFeedEntrance = true;
      pageStatus = "loading";
    } else {
      // Keep the mounted feed and ticker until the replacement is ready.
      // Replaying height-based entrances on filter changes collapses the page.
      animateFeedEntrance = feedStatus === "idle" || feedStatus === "loading";
      feedStatus = FEED_ON_REQUEST[feedStatus];
      // The replacement supersedes any page request that was in flight.
      if (pageStatus === "loading") pageStatus = "idle";
    }

    try {
      const { url, headers, limit, key } = feedRequest(append ? lastCursor : null);

      /** @type {Incident[] | null} */
      let incidents = getCachedEntry(apiCache, key, API_CACHE_TTL_MS);
      if (!incidents) {
        incidents = await retryWithBackoff(async () => {
          const res = await fetch(url, { signal, headers });
          if (!res.ok) {
            throw new Error(
              `Failed to fetch incidents: ${res.status} ${res.statusText}`,
            );
          }
          return await res.json();
        }, 3, 1000);
        if (requestId !== currentRequestId) return;
        if (!Array.isArray(incidents)) throw new Error("Invalid incidents data: expected array");
        setCachedEntry(apiCache, key, incidents, MAX_API_CACHE_ENTRIES);
        lastUpdated = new Date();
      }

      processIncidents(incidents, !append);
      if (!append) {
        feedStatus = "ready";
        syncSigAlerts();
      }
      pageStatus = incidents.length < limit ? "end" : "idle";
    } catch (err) {
      if (signal.aborted || requestId !== currentRequestId) return;
      if (err instanceof Error && err.name === "AbortError") return;
      console.error("Error fetching incidents:", err);
      if (!silent) addToast(t("toast.failedLoadIncidents"), "error");
      if (append) {
        // Keep the cursor so the retry asks for the same page.
        pageStatus = "failed";
      } else {
        // Do not leave the previous source's results under a new source label.
        seenCompositeKeys.clear();
        lastCursor = null;
        posts = [];
        feedStatus = "failed";
        pageStatus = "end";
      }
    } finally {
      if (currentController === controller) {
        currentController = null;
      }
    }
  }

  /** Abort the feed request in flight and return to the state it started from. */
  function cancelFeedRequest() {
    currentController?.abort();
    currentController = null;
    currentRequestId++;
    feedStatus = FEED_ON_CANCEL[feedStatus] ?? feedStatus;
    if (pageStatus === "loading") pageStatus = "idle";
  }

  /**
   * @param {Incident[]} incidents
   * @param {boolean} replaceFeed
   */
  function processIncidents(incidents, replaceFeed) {
    // Reset pagination only when the winning request commits its results.
    if (replaceFeed) {
      seenCompositeKeys.clear();
      lastCursor = null;
    }
    const newProcessedPosts = incidents
      .filter((incident) => {
        if (!incident || typeof incident !== "object") return false;
        if (
          !incident.incident_no ||
          !incident.timestamp
          // Removed map_filename requirement to support sources without maps
          // || !incident.map_filename
        ) {
          return false;
        }
        return true;
      })
      .filter((incident) => {
        const duplicateKey = `${incident.incident_no}-${incident.timestamp}-${incident.location}`;
        if (seenCompositeKeys.has(duplicateKey)) {
          return false;
        }
        seenCompositeKeys.add(duplicateKey);
        return true;
      })
      .map((incident) => buildPostFromIncident(incident));

    // Sort by timestamp (newest first) after merging to ensure correct order
    posts = [...(replaceFeed ? [] : posts), ...newProcessedPosts].sort((a, b) => {
      const difference = timestampValue(b.timestamp) - timestampValue(a.timestamp);
      if (difference !== 0) return difference;
      // Tie-breaker: use ID if timestamps are identical
      return compareText(b.id, a.id);
    });

    if (incidents.length > 0) {
      const lastIncident = incidents[incidents.length - 1];
      lastCursor = `${lastIncident.timestamp}|${lastIncident.incident_no}`;
    }
  }

  /**
   * Append the next page. Automatic (scroll) loads stop after a failure;
   * an explicit tap retries it.
   *
   * @param {{ retryFailed?: boolean }} [options]
   */
  function loadMorePosts({ retryFailed = false } = {}) {
    if (activeSource === "map" || feedStatus !== "ready") return;
    if (pageStatus === "idle" || (retryFailed && pageStatus === "failed")) {
      fetchIncidents({ append: true });
    }
  }

  const debouncedHandleScroll = debounce(() => {
    const scrollTop = window.scrollY || document.documentElement.scrollTop;
    const scrollHeight = document.documentElement.scrollHeight;
    const clientHeight = window.innerHeight;
    const scrollBottom = scrollHeight - scrollTop - clientHeight;

    if (suppressAutoLoadUntilScroll) {
      if (Math.abs(scrollTop - autoLoadUnlockScrollTop) <= 24) {
        return;
      }
      suppressAutoLoadUntilScroll = false;
    }

    if (
      suspendFeedMiniMaps &&
      Math.abs(scrollTop - miniMapSuspendScrollTop) > 24
    ) {
      suspendFeedMiniMaps = false;
    }

    if (scrollBottom < 600) loadMorePosts();
  }, 100);

  function forceLoadMore() {
    loadMorePosts({ retryFailed: true });
  }

  /**
   * Commit one stats response as the displayed data.
   *
   * @param {IncidentStatsResponse} stats
   * @param {string} period
   * @param {string} key
   */
  function applyStats(stats, period, key) {
    eventsToday = stats.eventsToday;
    eventsLastHour = stats.eventsLastHour;
    eventsActive = stats.eventsActive;
    totalIncidents = stats.totalIncidents;
    // Important: Create new array reference for caching to trigger Svelte reactivity
    hourlyData = (stats.hourlyData || []).map(Number);
    previousPeriodData = stats.previousPeriodData ??
      (period === "day" ? stats.previousWeekHourlyData ?? null : null);
    historicalCurrentHourAverage = stats.historicalCurrentHourAverage ?? null;
    historicalHourSampleCount = stats.historicalHourSampleCount ?? 0;
    statsReferenceTime = stats.generatedAt || "";
    incidentsByType = Object.fromEntries(
      Object.entries(stats.incidentsByType).sort(([, a], [, b]) => b - a),
    );
    topLocations = Object.fromEntries(
      Object.entries(stats.topLocations).sort(([, a], [, b]) => b - a),
    );
    statsPeriod = period;
    statsDataKey = key;
  }

  async function fetchIncidentStats() {
    const requestId = ++currentStatsRequestId;

    if (statsController) {
      statsController.abort();
    }
    const controller = new AbortController();
    statsController = controller;
    const signal = controller.signal;
    const period = timeFilter;

    try {
      const url = buildStatsUrl(period, activeSource);

      const cachedStats = getCachedEntry(statsCache, url, STATS_CACHE_TTL_MS);
      if (cachedStats) {
        if (requestId === currentStatsRequestId) applyStats(cachedStats, period, url);
        return;
      }

      const fetchFn = async () => {
        const res = await fetch(url, { signal });
        if (!res.ok) {
          throw new Error(
            `Failed to fetch incident stats: ${res.status} ${res.statusText}`,
          );
        }
        return await res.json();
      };

      /** @type {IncidentStatsResponse} */
      const stats = await retryWithBackoff(fetchFn, 3, 1000);

      if (signal.aborted || requestId !== currentStatsRequestId) {
        return;
      }

      setCachedEntry(statsCache, url, stats, MAX_STATS_CACHE_ENTRIES);
      applyStats(stats, period, url);
    } catch (err) {
      if (!signal.aborted && requestId === currentStatsRequestId && (!(err instanceof Error) || err.name !== "AbortError")) {
        console.error("Error fetching incident stats:", err);
        addToast(t("toast.failedLoadIncidentStats"), "error");
      }
    } finally {
      if (requestId === currentStatsRequestId) {
        statsController = null;
      }
    }
  }

  /**
   * @param {string} postId
   */
  async function likePost(postId) {
    stopUpdateRequest();
    const post = posts.find((p) => p.id === postId);
    // idle | failed ──click──▶ pending ──ok──▶ idle
    //                             └──fail──▶ failed (count restored, button shakes)
    if (!post || post.likeStatus === "pending") return;

    const originalLikes = post.likes;
    const wasLiked = Boolean(post.likedByUser);
    const nextLikes = Math.max(0, originalLikes + (wasLiked ? -1 : 1));

    posts = posts.map((p) =>
      p.id === postId
        ? {
            ...p,
            likes: nextLikes,
            likedByUser: !wasLiked,
            likeStatus: "pending",
          }
        : p,
    );

    try {
      const method = wasLiked ? "DELETE" : "POST";
      const fetchFn = async () => {
        const res = await fetch(`/api/incidents/${postId}/like`, { method });
        if (!res.ok) {
          throw new Error(`Failed to ${wasLiked ? "unlike" : "like"} post`);
        }
        return await res.json();
      };

      /** @type {LikeResponse} */
      const data = await retryWithBackoff(fetchFn, 2, 500);
      clearIncidentCaches();
      posts = posts.map((p) =>
        p.id === postId
          ? {
              ...p,
              likes: data.likes,
              likedByUser: Boolean(data.liked_by_user),
              likeStatus: "idle",
            }
          : p,
      );
    } catch (err) {
      console.error("Error updating like:", err);
      addToast(
        wasLiked ? t("toast.failedUnlikePost") : t("toast.failedLikePost"),
        "error",
      );
      posts = posts.map((p) =>
        p.id === postId
          ? {
              ...p,
              likes: originalLikes,
              likedByUser: wasLiked,
              likeStatus: "failed",
            }
          : p,
      );
    }
  }

  /**
   * @param {string} postId
   */
  function toggleComments(postId) {
    posts = posts.map((post) =>
      post.id === postId ? { ...post, showComments: !post.showComments } : post,
    );
  }

  /**
   * @param {string} postId
   * @param {string | null} [commentContent=null]
   */
  async function submitComment(postId, commentContent = null) {
    stopUpdateRequest();
    const post = posts.find((p) => p.id === postId);
    const commentText =
      commentContent !== null ? commentContent : post?.newComment;

    // idle | failed ──send──▶ submitting ──ok──▶ idle
    //                             └──fail──▶ failed (draft text restored)
    if (!post || post.commentStatus === "submitting") return;
    if (!commentText || commentText.trim() === "") return;

    const userComments = post.comments.filter(
      (c) => c.username === currentUsername,
    );
    if (userComments.length >= 2) {
      addToast(t("toast.commentLimitReached"), "warning");
      return;
    }

    const newCommentObj = {
      username: currentUsername,
      comment: commentText.trim(),
      timestamp: new Date().toISOString(),
    };

    const originalComments = [...post.comments];

    const optimisticComment = { ...newCommentObj, id: `temp-${Date.now()}` };
    posts = posts.map((p) =>
      p.id === postId
        ? {
            ...p,
            comments: [...p.comments, optimisticComment],
            newComment: "",
            commentStatus: "submitting",
          }
        : p,
    );

    try {
      const fetchFn = async () => {
        const res = await fetch(`/api/incidents/${postId}/comment`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(newCommentObj),
        });
        if (!res.ok) {
          throw new Error(`Failed to submit comment`);
        }
        return await res.json();
      };

      /** @type {CommentResponse} */
      const data = await retryWithBackoff(fetchFn, 2, 500);
      clearIncidentCaches();
      posts = posts.map((p) =>
        p.id === postId
          ? { ...p, comments: data.comments, newComment: "", commentStatus: "idle" }
          : p,
      );
      addToast(t("toast.commentAdded"), "success");
    } catch (err) {
      console.error("Error submitting comment:", err);
      addToast(t("toast.failedSubmitComment"), "error");
      posts = posts.map((p) =>
        p.id === postId
          ? {
              ...p,
              comments: originalComments,
              // The overlay cleared its input on send; give the draft back.
              newComment: commentText,
              commentStatus: "failed",
            }
          : p,
      );
    }
  }

  /**
   * @param {string} postId
   */
  function toggleDescription(postId) {
    posts = posts.map((post) =>
      post.id === postId
        ? { ...post, showFullDescription: !post.showFullDescription }
        : post,
    );
  }

  /**
   * @param {string} postId
   */
  function toggleExpand(postId) {
    expandedPostId = expandedPostId === postId ? null : postId;
  }

  /**
   * @param {TouchEvent} e
   */
  function handleTouchStart(e) {
    // A second finger means pinch or scroll, not a view swipe. Sheets, the tab bar,
    // stats, headlines, comments and text fields own their horizontal drags.
    if (
      activeSource === "map" || e.touches.length !== 1 ||
      (e.target instanceof Element && e.target.closest("dialog, nav, input, .stats-panel-shell, .comments-overlay, .ticker"))
    ) {
      cancelSwipe();
      return;
    }
    touchStartX = e.touches[0].clientX;
    touchStartY = e.touches[0].clientY;
    touchEndX = touchStartX;
    touchEndY = touchStartY;
    swipePhase = "tracking";
  }

  /**
   * @param {TouchEvent} e
   */
  function handleTouchMove(e) {
    if (swipePhase === "idle") return;
    if (activeSource === "map" || e.touches.length !== 1) {
      cancelSwipe();
      return;
    }

    touchEndX = e.touches[0].clientX;
    touchEndY = e.touches[0].clientY;

    const diffX = touchStartX - touchEndX;
    const diffY = touchEndY - touchStartY;

    if (Math.abs(diffX) > 20 && Math.abs(diffY) < verticalThreshold) {
      const nextDirection = diffX > 0 ? "left" : "right";
      if (swipeDirection !== nextDirection) swipeDirection = nextDirection;
      swipePhase = "swiping";
    } else {
      swipePhase = "tracking";
    }
  }

  function handleTouchEnd() {
    if (swipePhase === "idle") return;
    if (activeSource === "map") {
      cancelSwipe();
      return;
    }

    const diffX = touchStartX - touchEndX;
    const diffY = Math.abs(touchStartY - touchEndY);

    if (Math.abs(diffX) > swipeThreshold && diffY < verticalThreshold) {
      setCondensedView(diffX > 0);
      if (navigator.vibrate) navigator.vibrate(50);
    }

    swipePhase = "idle";
  }

  // The browser took over the touch (scroll, system gesture): drop the swipe
  // so its indicator cannot stay on screen.
  function cancelSwipe() {
    swipePhase = "idle";
  }

  function toggleView() {
    setCondensedView(!condensedView);
  }

  // Event handlers for components
  /**
   * @param {PostIdEvent} event
   */
  function handlePostLike(event) {
    likePost(event.detail.postId);
  }

  /**
   * @param {PostIdEvent} event
   */
  function handlePostToggleComments(event) {
    toggleComments(event.detail.postId);
  }

  /**
   * @param {PostShareEvent} event
   */
  function handlePostShare(event) {
    shareRequest = event.detail;
  }

  /** @param {Post} post */
  function showPostOnMap(post) {
    mapPanTo.set({ id: post.id, latitude: post.latitude, longitude: post.longitude, incident: post });
    setSourceFilter("map");
  }

  /**
   * @param {PostIdEvent} event
   */
  function handlePostToggleDescription(event) {
    toggleDescription(event.detail.postId);
  }

  /**
   * @param {{ postId: string, comment: string }} submission
   */
  function handleCommentSubmission(submission) {
    submitComment(submission.postId, submission.comment);
  }

  /**
   * @param {PostIdEvent} event
   */
  function handleTableToggleExpand(event) {
    toggleExpand(event.detail.postId);
  }

  /**
   * @param {PostIdEvent} event
   */
  function handleTableCloseComments(event) {
    const post = posts.find((p) => p.id === event.detail.postId);
    if (post && post.showComments) {
      posts = posts.map((p) =>
        p.id === event.detail.postId ? { ...p, showComments: false } : p,
      );
    }
  }

  onMount(() => {
    const systemTheme = window.matchMedia("(prefers-color-scheme: dark)");
    const storedMode = localStorage.getItem("darkMode");
    const storedAccessibilityMode = localStorage.getItem(ACCESSIBILITY_MODE_STORAGE_KEY);
    darkMode = storedMode ? storedMode === "true" : systemTheme.matches;
    accessibilityMode = storedAccessibilityMode === "true";
    applyUserPreferences();

    // Keep following the system (sunset switching) until the visitor picks a theme.
    const followSystemTheme = (event) => {
      if (localStorage.getItem("darkMode")) return;
      darkMode = event.matches;
      applyUserPreferences();
    };
    systemTheme.addEventListener("change", followSystemTheme);

    const connection = /** @type {Navigator & { connection?: { saveData?: boolean, effectiveType?: string } }} */ (navigator).connection;
    const shouldPreloadMap =
      !connection?.saveData && !["slow-2g", "2g"].includes(connection?.effectiveType || "");
    const mapPreloadTimer = shouldPreloadMap
      ? window.setTimeout(() => void preloadMapResources(), 2500)
      : 0;

    currentUsername =
      localStorage.getItem("username") || generateRandomUsername();
    if (!localStorage.getItem("username")) {
      localStorage.setItem("username", currentUsername);
    }

    window.addEventListener("online", updateOnlineStatus);
    window.addEventListener("offline", updateOnlineStatus);
    updateOnlineStatus();

    // Removed 60s fetchIncidents interval to prevent screen wiping

    window.addEventListener("scroll", debouncedHandleScroll, { passive: true });

    if (scrollContainer) {
      scrollContainer.addEventListener("touchstart", handleTouchStart, {
        passive: true,
      });
      scrollContainer.addEventListener("touchmove", handleTouchMove, {
        passive: true,
      });
      scrollContainer.addEventListener("touchend", handleTouchEnd, {
        passive: true,
      });
      scrollContainer.addEventListener("touchcancel", cancelSwipe, {
        passive: true,
      });
    }

    const refresh = () => {
      if (connectivity === "offline" || activeSource === "map") return;
      fetchHeadlines();
      if (isFeedBusy(feedStatus) || pageStatus === "loading") return;
      // A failed feed recovers on its own once the API is reachable again; the
      // error panel already explains the failure, so retries stay quiet.
      if (feedStatus === "failed") fetchIncidents({ silent: true });
      else if (feedStatus === "ready") checkForUpdates();
      if (shouldFetchStats()) fetchIncidentStats();
    };
    let updateInterval;
    const unsubscribeVisibility = pageVisible.subscribe((visible) => {
      document.body.classList.toggle("page-hidden", !visible);
      clearInterval(updateInterval);
      if (visible) {
        refresh();
        updateInterval = setInterval(refresh, 20000);
      } else {
        stopUpdateRequest();
        stopStatsRequest();
      }
    });

    return () => {
      clearInterval(updateInterval);
      unsubscribeVisibility();
      systemTheme.removeEventListener("change", followSystemTheme);
      currentController?.abort();
      stopUpdateRequest();
      stopStatsRequest();
      debouncedHandleScroll.cancel();
      document.body.classList.remove("page-hidden");
      if (mapPreloadTimer) window.clearTimeout(mapPreloadTimer);
      window.removeEventListener("online", updateOnlineStatus);
      window.removeEventListener("offline", updateOnlineStatus);
      window.removeEventListener("scroll", debouncedHandleScroll);
      if (scrollContainer) {
        scrollContainer.removeEventListener("touchstart", handleTouchStart);
        scrollContainer.removeEventListener("touchmove", handleTouchMove);
        scrollContainer.removeEventListener("touchend", handleTouchEnd);
        scrollContainer.removeEventListener("touchcancel", cancelSwipe);
      }
    };
  });

  /**
   * @param {StringDetailEvent} event
   */
  function handleSourceChange(event) {
    setSourceFilter(event.detail);
  }

  /**
   * @param {StringDetailEvent} event
   */
  function handleStatsTimeFilter(event) {
    setTimeFilter(event.detail);
  }

  /**
   * @param {StringDetailEvent} event
   */
  function handleStatsTypeFilter(event) {
    filterByType(event.detail);
  }

  /**
   * @param {StringDetailEvent} event
   */
  function handleStatsLocationFilter(event) {
    filterByLocation(event.detail);
  }

  async function checkForUpdates() {
    // Reconciling only makes sense against a feed that is on screen: in the
    // failed state it would fill `posts` behind the error panel.
    if (updateController || document.hidden || connectivity === "offline" || activeSource === "map" || feedStatus !== "ready") return;
    const controller = new AbortController();
    updateController = controller;
    const requestId = currentRequestId;
    try {
      const { url, headers } = feedRequest();
      const res = await fetch(url, { signal: controller.signal, headers });
      if (!res.ok) return;
      const incidents = await res.json();
      if (controller.signal.aborted || requestId !== currentRequestId || !Array.isArray(incidents)) return;
      lastUpdated = new Date();

      const result = reconcileIncidents(posts, incidents);
      if (result.posts === posts) return;
      clearAllClientCaches();
      posts = result.posts;
      for (const post of result.additions) {
        seenCompositeKeys.add(`${post.id}-${post.timestamp}-${post.location}`);
      }
      const newCount = result.additions.length - result.replaced;
      if (newCount > 0) {
        addToast(t("toast.newIncidents", { count: newCount }), "info");
      }
    } catch (err) {
      if (!controller.signal.aborted) console.error("Error checking for updates:", err);
    } finally {
      if (updateController === controller) updateController = null;
    }
  }

</script>

<div class="container" bind:this={scrollContainer}>
  <Header
    {showEventCounters}
    {darkMode}
    {accessibilityMode}
    {activeSource}
    on:toggleEventCounters={toggleEventCounters}
    on:toggleDarkMode={toggleDarkMode}
    on:toggleAccessibilityMode={toggleAccessibilityMode}
  >
    <div class="toolbar" class:search-expanded={searchExpanded}>
      <div class="tabs-container">
        <SourceTabs
          {activeSource}
          on:changeSource={handleSourceChange}
        />
      </div>
      <div class="search-wrapper">
        <SearchBar
          bind:value={searchQuery}
          bind:expanded={searchExpanded}
          on:activate={() => activeSource === "map" && setSourceFilter("CHP")}
        />
      </div>
    </div>
  </Header>

  <main class="page" class:map-page={activeSource === "map"}>
    {#if activeSource !== "map"}
      <div
        id="incident-stats"
        class="stats-panel-shell"
        use:expandPanel={showEventCounters}
        class:expanded={showEventCounters}
        aria-hidden={!showEventCounters}
        inert={!showEventCounters}
      >
        <div class="stats-panel-content">
          {#if $statsPanel.component}
            <svelte:component
              this={$statsPanel.component}
              {eventsToday}
              {eventsLastHour}
              {eventsActive}
              {totalIncidents}
              {timeFilter}
              dataPeriod={statsPeriod}
              pending={statsDataKey !== buildStatsUrl(timeFilter, activeSource)}
              {hourlyData}
              {previousPeriodData}
              {historicalCurrentHourAverage}
              {historicalHourSampleCount}
              referenceTime={statsReferenceTime}
              {incidentsByType}
              {topLocations}
              {selectedTypes}
              {selectedLocations}
              on:filterTime={handleStatsTimeFilter}
              on:filterType={handleStatsTypeFilter}
              on:filterLocation={handleStatsLocationFilter}
              on:resetTypeFilters={resetTypeFilters}
              on:resetLocationFilters={resetLocationFilters}
            />
          {/if}
        </div>
      </div>

      <HeadlineTicker {headlines} status={headlineStatus} onSelect={showPostOnMap} />

      {#if import.meta.env.VITE_MOCK_DATA}
        <p class="mock-data-notice">Demo mode: sample incidents, not live reports</p>
      {/if}

      <div class="feed-heading">
        <div>
          <h2>{t(commutesShown ? "commute.title" : `feed.${activeSource}.title`, { count: commutesShown })}</h2>
          <p>{t(commutesShown ? "commute.agencies" : `feed.${activeSource}.agency`, { count: commutesShown })}{#if feedSummary}<span class="feed-summary">{feedSummary}</span>{/if}</p>
        </div>
        <ViewToggle
          {condensedView}
          swipeIndicator={swipePhase === "swiping"}
          {swipeDirection}
          on:toggle={toggleView}
        />
      </div>

      {#if activeSource === "CHP"}
        <CommuteBar
          {commutes}
          reversingId={reversingCommuteId}
          onAdd={() => openCommuteSheet(null)}
          onEdit={openCommuteSheet}
          onReverse={reverseCommute}
          onToggle={toggleCommute}
        />
      {/if}

      <ActiveFilters
        types={selectedTypes}
        locations={selectedLocations}
        onRemoveType={filterByType}
        onRemoveLocation={filterByLocation}
        onClear={clearFilters}
      />
    {/if}

    {#if activeSource === "map" && !$mapTab.component}
      {#if $mapTab.status === "failed"}
        <div class="empty-state" role="alert">
          <div class="empty-icon"><WifiOff size={25} /></div>
          <p>{t("state.mapLoadFailed")}</p>
          <button class="empty-action" type="button" on:click={() => location.reload()}>Reload page</button>
        </div>
      {:else}
        <div class="map-loading" role="status">{t("state.loadingMap")}</div>
      {/if}
    {/if}

    <!-- Load the map tab lazily, then keep it mounted after the first open -->
    {#if $mapTab.component}
      <div style={activeSource === "map" ? "" : "display:none"}>
        <svelte:component this={$mapTab.component} isVisible={activeSource === "map"} {darkMode} {commutes} onToggleCommute={toggleCommute} />
      </div>
    {/if}

    {#if activeSource !== "map"}
      <section class="feed-region" aria-label="Incidents" aria-busy={isFeedBusy(feedStatus)} inert={isFeedBusy(feedStatus) && posts.length > 0}>
        {#if feedStatus === "idle" || feedStatus === "loading"}
          <div class="loading-container" in:fade={{ duration: 150 }}>
            {#each Array(6) as _}
              <SkeletonCard />
            {/each}
          </div>
        {:else if feedStatus === "failed" || feedStatus === "retrying"}
          <div class="empty-state" role="alert" in:fade={{ duration: 150 }}>
            <div class="empty-icon"><WifiOff size={25} /></div>
            <p>{t("state.loadIncidentsUnavailable")}</p>
            <p>Check your connection and try again.</p>
            <button class="empty-action" type="button" disabled={feedStatus === "retrying"} on:click={() => fetchIncidents()}>{feedStatus === "retrying" ? "Trying again…" : "Try again"}</button>
          </div>
        {:else if posts.length === 0 && commutesShown && !hasFilters}
          <div class="empty-state" in:fade={{ duration: 150 }}>
            <div class="empty-icon"><CircleCheck size={25} /></div>
            <p>{t("commute.clearTitle", { count: commutesShown })}</p>
            <p>{t("commute.clearSubtitle")}</p>
            <button class="empty-action" type="button" on:click={() => setCommutes(commutes.map((commute) => ({ ...commute, on: false })))}>{t("commute.showAll")}</button>
          </div>
        {:else if posts.length === 0}
          <div class="empty-state" in:fade={{ duration: 150 }}>
            <div class="empty-icon"><Inbox size={25} /></div>
            <p>{t(hasFilters ? "state.noFilteredTitle" : "state.noIncidentsTitle")}</p>
            <p>{t(hasFilters ? "state.noFilteredSubtitle" : "state.noIncidentsSubtitle")}</p>
            {#if hasFilters}
              <button class="empty-action" type="button" on:click={clearFilters}>{t("filters.clearAll")}</button>
            {/if}
          </div>
        {:else if displayPosts.length === 0}
          <div class="empty-state" in:fade={{ duration: 150 }}>
            <div class="empty-icon"><SearchX size={25} /></div>
            <p>{t("state.noSearchTitle")}</p>
            <p>{t("state.noSearchSubtitle")}</p>
            <button class="empty-action" type="button" on:click={() => (searchQuery = "")}>Show all incidents</button>
          </div>
        {:else if condensedView}
          {#if $postTable.component}
            <svelte:component
              this={$postTable.component}
              posts={displayPosts}
              {animateFeedEntrance}
              {searchQuery}
              {expandedPostId}
              {darkMode}
              on:toggleExpand={handleTableToggleExpand}
              on:closeComments={handleTableCloseComments}
              on:like={handlePostLike}
              on:toggleComments={handlePostToggleComments}
              on:share={handlePostShare}
              on:toggleDescription={handlePostToggleDescription}
              onSubmitComment={handleCommentSubmission}
              on:goToMap={() => setSourceFilter("map")}
            />
          {/if}
        {:else}
          <div class="feed" in:fade={{ duration: 200 }}>
            {#each displayPosts as post, i (post.compositeId)}
              <PostCard
                {post}
                index={i}
                {animateFeedEntrance}
                {searchQuery}
                {darkMode}
                suspendMiniMaps={suspendFeedMiniMaps}
                on:like={handlePostLike}
                on:toggleComments={handlePostToggleComments}
                on:share={handlePostShare}
                on:toggleDescription={handlePostToggleDescription}
                onSubmitComment={handleCommentSubmission}
                on:goToMap={() => setSourceFilter("map")}
              />
            {/each}
          </div>
        {/if}

      </section>

      {#if pageStatus !== "end" && posts.length >= postsPerPage}
        <button
          class="scroll-indicator"
          class:failed={pageStatus === "failed"}
          type="button"
          on:click={forceLoadMore}
          aria-busy={pageStatus === "loading"}
        >
          {t(pageStatus === "failed"
            ? "state.loadMoreFailed"
            : pageStatus === "loading" ? "state.loadingMore" : "state.moreIncidentsAvailable")}
        </button>
      {/if}
    {/if}

    <footer class="app-footer">
      <p>
        Incident data comes from public agency feeds and can be delayed or incomplete. In an emergency, call 911.
      </p>
      <p>
        Created and Developed by <a
          href="https://github.com/DuffyAdams"
          target="_blank"
          rel="noopener noreferrer">Duffy Adams</a
        >
      </p>
    </footer>
  </main>

  <ToastContainer />
  {#if commuteSheetFor && $commuteSheet.component}
    <svelte:component
      this={$commuteSheet.component}
      commute={commuteSheetFor.commute}
      onClose={() => (commuteSheetFor = null)}
      onSave={(next) => closeCommuteSheet((id) => putCommute(commutes, next, id))}
      onRemove={() => closeCommuteSheet((id) => commutes.filter((commute) => commute.id !== id))}
    />
  {/if}
  {#if shareRequest}
    <ShareDialog
      post={shareRequest.post}
      elements={shareRequest.elements}
      onClose={() => (shareRequest = null)}
    />
  {/if}
</div>

<style>
  .container {
    width: 100%;
    touch-action: pan-y pinch-zoom;
  }

  .page {
    max-width: 1280px;
    margin: 0 auto;
    padding-inline:
      max(var(--page-gutter), env(safe-area-inset-left))
      max(var(--page-gutter), env(safe-area-inset-right));
    padding-bottom: calc(var(--tabbar-height) + 16px);
  }

  .mock-data-notice {
    margin: 12px 0 0;
    color: var(--text-muted);
    font-size: 0.8125rem;
  }

  .feed-heading {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 8px 16px;
    padding: 24px 0 16px;
  }

  .feed-heading > div { flex: 1 1 0; min-width: min-content; }

  .feed-heading h2 {
    margin: 0;
    font-size: 1.75rem;
    font-weight: 700;
    line-height: 1.2;
    letter-spacing: -0.02em;
  }

  .feed-heading p { margin: 2px 0 0; color: var(--text-muted); font-size: 0.875rem; }
  .feed-summary { white-space: nowrap; font-variant-numeric: tabular-nums; }
  .feed-summary::before { content: "·"; margin: 0 0.4em; }

  .feed-region { position: relative; transition: opacity 0.15s ease; }

  /* Dim only when a response is slow; fast responses never flash. */
  .feed-region[inert] { opacity: 0.5; transition: opacity 0.2s ease 0.15s; }

  .feed,
  .loading-container {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr));
    gap: 16px;
  }

  .stats-panel-shell {
    height: 0;
    overflow: hidden;
    overflow-anchor: none;
    visibility: hidden;
    transition:
      height 360ms var(--ease-out),
      visibility 360ms step-end;
  }

  .stats-panel-shell.expanded {
    visibility: visible;
    transition: height 360ms var(--ease-out);
  }

  .stats-panel-content { display: flow-root; }

  .empty-state {
    max-width: 420px;
    margin: 0 auto;
    padding: 72px 16px;
    color: var(--text-muted);
    text-align: center;
  }

  .empty-icon { display: flex; justify-content: center; margin-bottom: 12px; }
  .empty-icon :global(svg) { width: 40px; height: 40px; stroke-width: 1.5; }
  .empty-state p { margin: 0; }
  .empty-state p:first-of-type { margin-bottom: 4px; color: var(--text-main); font-size: 1.0625rem; font-weight: 600; }

  .empty-action {
    min-height: 44px;
    margin-top: 20px;
    padding: 0 20px;
    border: 0;
    border-radius: var(--radius-md);
    background: var(--button-bg);
    color: #fff;
    font-weight: 600;
    cursor: pointer;
  }

  .empty-action:hover:not(:disabled) { background: var(--button-hover); }
  .empty-action:disabled { opacity: 0.6; cursor: wait; }

  .map-loading { padding: 72px 16px; color: var(--text-muted); text-align: center; }

  .scroll-indicator {
    display: block;
    min-height: 44px;
    margin: 24px auto 0;
    padding: 0 24px;
    border: 0;
    border-radius: var(--radius-md);
    background: var(--fill);
    color: var(--accent-primary);
    font-weight: 600;
    cursor: pointer;
  }

  .scroll-indicator.failed { color: var(--error-color); }

  .app-footer {
    margin-top: 40px;
    padding: 20px 0 8px;
    border-top: 1px solid var(--border-color);
    color: var(--text-muted);
    font-size: 0.8125rem;
    text-align: center;
  }

  .app-footer p { margin: 0 0 4px; }
  .app-footer a { color: var(--accent-primary); text-decoration: none; }
  .app-footer a:hover { text-decoration: underline; text-underline-offset: 3px; }

  /* Navigation: second header row on tablets, inline on desktop, tab bar on phones. */
  .toolbar {
    order: 2;
    flex: 1 0 100%;
    display: flex;
    align-items: center;
    gap: 12px;
    min-width: 0;
    padding-bottom: 8px;
  }

  .tabs-container { flex: 1 1 auto; min-width: 0; }
  .search-wrapper { flex: none; margin-left: auto; }

  @media (min-width: 1160px) {
    .toolbar { order: 0; flex: 1 1 0; padding-bottom: 0; }
    .tabs-container { flex: none; }
  }

  @media (max-width: 650px) {
    .feed-heading { padding: 16px 0 12px; }
    .feed-heading h2 { font-size: 1.625rem; }
    .feed-summary { display: block; }
    .feed-summary::before { content: none; }

    .toolbar {
      position: fixed;
      inset: auto 0 0;
      gap: 0;
      min-height: 56px;
      padding: 3px 6px calc(4px + env(safe-area-inset-bottom));
      border-top: 1px solid var(--border-color);
      background: var(--bg-bar);
      -webkit-backdrop-filter: saturate(180%) blur(20px);
      backdrop-filter: saturate(180%) blur(20px);
    }

    .tabs-container { margin-right: 48px; }

    .search-wrapper {
      position: absolute;
      left: calc(100% - 52px);
      right: 6px;
      margin: 0;
    }

    /* Search moves to the top so the keyboard never covers the field or results. */
    .toolbar.search-expanded {
      inset: 0 0 auto;
      padding: calc(3px + env(safe-area-inset-top)) 6px 4px;
      border-top: 0;
      border-bottom: 1px solid var(--border-color);
      background: var(--bg-base);
    }

    /* Retain the tabs' intrinsic height while removing them from focus/accessibility. */
    .search-expanded .tabs-container { visibility: hidden; }
    .search-expanded .search-wrapper { left: 8px; right: 8px; }

    /* The map fills the space between the bars, like a native map screen. */
    .map-page { padding: 0 0 var(--tabbar-height); }
    .map-page .app-footer { display: none; }
  }
</style>
