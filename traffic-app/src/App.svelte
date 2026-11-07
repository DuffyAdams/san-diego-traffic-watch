<script>
  import { onMount } from "svelte";
  import SearchX from "lucide-svelte/icons/search-x";
  import Inbox from "lucide-svelte/icons/inbox";
  import WifiOff from "lucide-svelte/icons/wifi-off";
  import { fade } from "./utils/motion.js";
  import { expandPanel } from "./utils/expandPanel.js";
  import { pageVisible } from "./stores/pageActivity.js";

  // Import components
  import Header from "./components/ui/Header.svelte";
  import HeadlineTicker from "./components/feed/HeadlineTicker.svelte";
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
    retryWithBackoff,
  } from "./utils/helpers.js";

  // Import stores
  import { addToast, removeToast } from "./stores/appStore.js";
  import { compareText, t } from "./utils/i18n.js";
  import { getCachedEntry, setCachedEntry } from "./utils/cache.js";
  import { buildIncidentsUrl, buildStatsUrl } from "./utils/apiUrls.js";
  import { buildPostFromIncident, fuzzyMatch, reconcileIncidents } from "./utils/incidents.js";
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
  let showActiveOnly = false;
  let timeFilter = "day";
  let searchQuery = "";
  let searchExpanded = false;
  let suspendFeedMiniMaps = false;
  let miniMapSuspendScrollTop = 0;
  /** @type {Set<string>} */
  let seenCompositeKeys = new Set();
  const mapTab = lazyComponent(() => import("./components/map/MapTab.svelte"));
  const statsPanel = lazyComponent(() => import("./components/stats/StatsPanel.svelte"));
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

  /** @type {Post[]} */
  let displayPosts = [];
  $: displayPosts = searchQuery
      ? posts.filter((p) => {
          const searchSpace = `${p.description} ${p.location} ${p.type || ""} ${p.neighborhood || ""} ${p.id}`;
          return fuzzyMatch(searchQuery, searchSpace);
      })
      : posts;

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
    if (source === "map") {
      cancelFeedRequest();
      stopStatsRequest();
      void mapTab.load();
      void preloadMapResources();
      return;
    }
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

  function toggleActiveOnly() {
    showActiveOnly = !showActiveOnly;
    fetchIncidents();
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
      const url = buildIncidentsUrl({
        limit: postsPerPage,
        cursor: append ? lastCursor : null,
        types: selectedTypes,
        locations: selectedLocations,
        activeOnly: showActiveOnly,
        source: activeSource,
      });

      /** @type {Incident[] | null} */
      let incidents = getCachedEntry(apiCache, url, API_CACHE_TTL_MS);
      if (!incidents) {
        incidents = await retryWithBackoff(async () => {
          const res = await fetch(url, { signal });
          if (!res.ok) {
            throw new Error(
              `Failed to fetch incidents: ${res.status} ${res.statusText}`,
            );
          }
          return await res.json();
        }, 3, 1000);
        if (requestId !== currentRequestId) return;
        if (!Array.isArray(incidents)) throw new Error("Invalid incidents data: expected array");
        setCachedEntry(apiCache, url, incidents, MAX_API_CACHE_ENTRIES);
      }

      processIncidents(incidents, !append);
      if (!append) feedStatus = "ready";
      pageStatus = incidents.length < postsPerPage ? "end" : "idle";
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

    const filteredPosts = showActiveOnly
      ? newProcessedPosts.filter((p) => p.active)
      : newProcessedPosts;

    // Sort by timestamp (newest first) after merging to ensure correct order
    posts = [...(replaceFeed ? [] : posts), ...filteredPosts].sort((a, b) => {
      const timeA = new Date(a.timestamp).getTime();
      const timeB = new Date(b.timestamp).getTime();
      if (timeB !== timeA) return timeB - timeA;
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
    // A second finger means pinch or scroll, not a view swipe.
    if (activeSource === "map" || e.touches.length !== 1) {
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
    const prefersDark = window.matchMedia(
      "(prefers-color-scheme: dark)",
    ).matches;
    const storedMode = localStorage.getItem("darkMode");
    const storedAccessibilityMode = localStorage.getItem(ACCESSIBILITY_MODE_STORAGE_KEY);
    darkMode = storedMode ? storedMode === "true" : prefersDark;
    accessibilityMode = storedAccessibilityMode === "true";
    applyUserPreferences();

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

  /**
   * @param {KeyboardEvent} event
   */
  function handleLoadMoreKeydown(event) {
    if (event.key === "Enter") {
      forceLoadMore();
    }
  }

  async function checkForUpdates() {
    // Reconciling only makes sense against a feed that is on screen: in the
    // failed state it would fill `posts` behind the error panel.
    if (updateController || document.hidden || connectivity === "offline" || activeSource === "map" || feedStatus !== "ready") return;
    const controller = new AbortController();
    updateController = controller;
    const requestId = currentRequestId;
    try {
      const url = buildIncidentsUrl({
        limit: postsPerPage,
        types: selectedTypes,
        locations: selectedLocations,
        activeOnly: showActiveOnly,
        source: activeSource,
      });
      const res = await fetch(url, { signal: controller.signal });
      if (!res.ok) return;
      const incidents = await res.json();
      if (controller.signal.aborted || requestId !== currentRequestId || !Array.isArray(incidents)) return;

      const result = reconcileIncidents(posts, incidents);
      if (result.posts === posts) return;
      clearAllClientCaches();
      posts = result.posts;
      for (const post of result.additions) {
        seenCompositeKeys.add(`${post.id}-${post.timestamp}-${post.location}`);
      }
      if (result.additions.length) {
        addToast(t("toast.newIncidents", { count: result.additions.length }), "info");
      }
    } catch (err) {
      if (!controller.signal.aborted) console.error("Error checking for updates:", err);
    } finally {
      if (updateController === controller) updateController = null;
    }
  }

</script>

<div class="container" bind:this={scrollContainer}>
  {#if import.meta.env.VITE_MOCK_DATA}
    <p class="mock-data-notice">Demo mode · Sample incidents, not live reports</p>
  {/if}
  {#if !accessibilityMode}
    <HeadlineTicker
      events={[
        ...posts.slice(0, 5),
        ...posts.filter(
          (p) =>
            p.active &&
            p.type &&
            p.type.toLowerCase().includes("sig") &&
            !posts.slice(0, 5).some((bp) => bp.id === p.id),
        ),
      ]}
    />
  {/if}
  <div class="header-surface">
    <Header
      {showEventCounters}
      {darkMode}
      {condensedView}
      accessibilityMode={accessibilityMode}
      {activeSource}
      on:toggleEventCounters={toggleEventCounters}
      on:toggleDarkMode={toggleDarkMode}
      on:toggleAccessibilityMode={toggleAccessibilityMode}
      on:toggleView={toggleView}
    />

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
    {/if}
  </div>

  <div class="toolbar-row">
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
    {#if activeSource !== "map"}
      <div class="toolbar-view-toggle">
        <ViewToggle
          {condensedView}
          swipeIndicator={swipePhase === "swiping"}
          {swipeDirection}
          on:toggle={toggleView}
        />
      </div>
    {/if}
  </div>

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
      <svelte:component this={$mapTab.component} isVisible={activeSource === "map"} {darkMode} />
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
      {:else if posts.length === 0}
        <div class="empty-state" in:fade={{ duration: 150 }}>
          <div class="empty-icon"><Inbox size={25} /></div>
          <p>{t("state.noIncidentsTitle")}</p>
          <p>{t("state.noIncidentsSubtitle")}</p>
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
              {postsPerPage}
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
      <div
        class="scroll-indicator"
        class:failed={pageStatus === "failed"}
        in:fade={{ duration: 150 }}
        on:click={forceLoadMore}
        role="button"
        tabindex="0"
        aria-busy={pageStatus === "loading"}
        on:keydown={handleLoadMoreKeydown}
      >
        {#if pageStatus === "failed"}
          <p>{t("state.loadMoreFailed")}</p>
        {:else}
          <div class="scroll-dots">
            <span class="dot"></span>
            <span class="dot"></span>
            <span class="dot"></span>
          </div>
          <p>{t("state.moreIncidentsAvailable")}</p>
        {/if}
      </div>
    {/if}
  {/if}

  <ToastContainer />
  {#if shareRequest}
    <ShareDialog
      post={shareRequest.post}
      elements={shareRequest.elements}
      onClose={() => (shareRequest = null)}
    />
  {/if}

  <footer class="app-footer" in:fade={{ delay: 400, duration: 200 }}>
    <div class="footer-content">
      <span class="footer-decorator">[</span>
      <p>
        Created and Developed by <a
          href="https://github.com/DuffyAdams"
          target="_blank"
          rel="noopener noreferrer">Duffy Adams</a
        >
      </p>
      <span class="footer-decorator">]</span>
    </div>
  </footer>
</div>

<style>
  .mock-data-notice {
    margin: 0;
    padding: 0.5rem 1rem;
    text-align: center;
    font-size: 0.85rem;
    color: var(--text-main);
    background: var(--bg-surface-elevated);
    border-bottom: 1px solid var(--border-color);
  }

  :global(html),
  :global(body) {
    margin: 0;
    padding: 0;
    width: 100%;
    max-width: 100%;
    position: relative;
  }

  :global(body) {
    font-family:
      "Inter",
      "Segoe UI",
      system-ui,
      -apple-system,
      sans-serif;
    transition:
      background-color 0.3s,
      color 0.3s;
    background-color: var(--bg-color);
    color: var(--text-color);
  }

  .container {
    max-width: 1440px;
    margin: 0 auto;
    padding: 1.25rem 1.5rem 2rem;
    box-sizing: border-box;
    width: 100%;
    position: relative;
    touch-action: pan-y;
  }

  .feed-region {
    position: relative;
  }

  .feed-region[aria-busy="true"]::before {
    content: "";
    position: absolute;
    top: -8px;
    inset-inline: 0;
    height: 2px;
    background: var(--accent-primary);
    border-radius: 999px;
  }

  .loading-container {
    display: flex;
    flex-wrap: wrap;
    gap: 1.25rem;
    justify-content: center;
    width: 100%;
    box-sizing: border-box;
  }

  .feed {
    display: flex;
    flex-wrap: wrap;
    gap: 1.25rem;
    justify-content: center;
    width: 100%;
    box-sizing: border-box;
  }

  .empty-state {
    text-align: center;
    max-width: 560px;
    margin: 2rem auto;
    padding: 4.5rem 2rem;
    color: var(--text-muted);
    background: var(--bg-surface);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-xl);
    corner-shape: squircle;
    box-shadow: var(--shadow-sm);
  }

  .header-surface {
    margin-top: 0.25rem;
    background: var(--bg-surface);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-xl);
    corner-shape: squircle;
    box-shadow: var(--shadow-md);
    overflow: clip;
  }

  .stats-panel-shell {
    height: 0;
    overflow: hidden;
    overflow-anchor: none;
    visibility: hidden;
    transition:
      height 420ms cubic-bezier(0.22, 1, 0.36, 1),
      visibility 420ms step-end;
  }

  .stats-panel-shell.expanded {
    visibility: visible;
    transition: height 420ms cubic-bezier(0.22, 1, 0.36, 1);
  }

  .stats-panel-content {
    display: flow-root;
  }

  @media (max-width: 720px) {
    .header-surface {
      border-radius: var(--radius-lg);
    }
  }

  .empty-icon { width: 58px; height: 58px; display: grid; place-items: center; margin: 0 auto 1rem; color: var(--accent-primary); background: var(--primary-lightest); border-radius: 18px; }
  .empty-state p:first-of-type { color: var(--text-main); font-weight: 700; font-size: 1.05rem; margin: 0 0 .4rem; }
  .empty-state p { margin: 0; }
  .empty-action { margin-top: 1.25rem; padding: .65rem 1rem; border: 1px solid var(--border-color); border-radius: 10px; background: var(--primary-lightest); color: var(--accent-primary); font-weight: 700; cursor: pointer; transition: transform .2s var(--ease-out), background .2s; }
  .empty-action:hover:not(:disabled) { background: var(--hover-bg); transform: translateY(-2px); }
  .empty-action:disabled { opacity: .65; cursor: wait; }

  /* Scroll indicator */
  .scroll-indicator {
    width: 100%;
    display: flex;
    flex-direction: column;
    align-items: center;
    max-width: 360px;
    padding: 1rem 1.5rem;
    color: var(--text-muted);
    font-size: 0.9rem;
    opacity: 0.8;
    cursor: pointer;
    transition: all 0.2s ease;
    margin: 1.5rem auto;
    border: 1px solid var(--border-color);
    border-radius: 999px;
    background: var(--bg-surface);
    box-shadow: var(--shadow-sm);
  }

  .scroll-indicator.failed {
    color: var(--accent-secondary);
    opacity: 1;
  }

  .scroll-indicator:hover {
    opacity: 1;
    transform: translateY(-3px);
    border-color: color-mix(in srgb, var(--accent-primary) 45%, var(--border-color));
    box-shadow: var(--shadow-md);
  }

  .scroll-dots {
    display: flex;
    gap: 3px;
    margin-bottom: 6px;
  }

  .dot {
    width: 6px;
    height: 6px;
    background-color: var(--text-muted);
    border-radius: 50%;
    animation: bounce 1.4s infinite ease-in-out both;
  }

  .dot:nth-child(1) {
    animation-delay: -0.32s;
  }
  .dot:nth-child(2) {
    animation-delay: -0.16s;
  }

  @keyframes bounce {
    0%,
    80%,
    100% {
      transform: translateY(0);
    }
    40% {
      transform: translateY(-8px);
    }
  }

  /* Footer */
  .app-footer {
    text-align: center;
    margin-top: 2rem;
    padding: 2rem 0 1rem 0;
    color: var(--text-muted);
    font-size: 0.8rem;
    letter-spacing: -0.01em;
    border-top: 1px solid var(--border-color);
    display: flex;
    justify-content: center;
  }

  .footer-content {
    display: inline-flex;
    align-items: center;
    gap: 0.5rem;
    padding: 0.3rem 0;
  }

  .footer-decorator {
    color: var(--accent-primary, var(--primary-color));
    font-weight: bold;
    opacity: 0.7;
  }

  .app-footer p {
    margin: 0;
    display: flex;
    align-items: center;
    gap: 0.4rem;
  }

  .app-footer a {
    color: var(--accent-primary, var(--primary-color));
    text-decoration: none;
    font-weight: bold;
    position: relative;
    transition: all 0.2s ease;
  }

  .app-footer a::after {
    content: "";
    position: absolute;
    bottom: -2px;
    left: 0;
    width: 100%;
    height: 1px;
    background-color: var(--accent-primary, var(--primary-color));
    transform: scaleX(0);
    transform-origin: right;
    transition: transform 0.3s ease;
  }

  .app-footer a:hover {
    color: var(--primary-light);
  }

  .app-footer a:hover::after {
    transform: scaleX(1);
    transform-origin: left;
  }

  /* Mobile responsive */
  @media (max-width: 768px) {
    .container {
      padding: 0.75rem;
    }
    .feed,
    .loading-container {
      gap: 1rem;
      padding: 0;
    }
  }

  @media (max-width: 480px) {
    .feed,
    .loading-container {
      gap: 0.5rem;
    }

    .container {
      padding: 0.55rem;
    }

    @media (max-width: 360px) {
      .container {
        padding: 0.5rem;
      }
    }
  }
  
  /* Toolbar layout */
  .toolbar-row {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto minmax(0, 1fr);
    align-items: center;
    width: 100%;
    margin: 0.85rem 0 1.2rem;
  }

  .toolbar {
    display: flex;
    flex-direction: row;
    gap: 0;
    width: fit-content;
    max-width: 100%;
    box-sizing: border-box;
    grid-column: 2;
    margin: 0;
    align-items: center;
    position: relative;
    padding: 0.38rem;
    border: 1px solid var(--border-color);
    border-radius: 20px;
    corner-shape: squircle;
    background: var(--bg-surface);
    box-shadow: var(--shadow-md);
  }
  
  .tabs-container {
    width: auto;
    min-width: 0;
    flex: 0 1 auto;
    display: flex;
    justify-content: center;
    overflow: hidden;
  }

  .search-wrapper {
    width: auto;
    flex: 0 0 auto;
    margin-left: .35rem;
    padding-left: .35rem;
    border-left: 1px solid var(--border-color);
  }

  .toolbar-view-toggle {
    display: flex;
    align-items: center;
    flex: 0 0 auto;
    grid-column: 3;
    justify-self: end;
  }

  @media (max-width: 767px) {
    .toolbar-row {
      display: block;
      margin: 0.85rem 0 1.2rem;
    }

    .toolbar {
      width: 100%;
    }

    .tabs-container {
      flex: 1 1 auto;
    }

    .toolbar-view-toggle {
      height: 0;
    }
  }
  @media (max-width: 650px) {
    .toolbar { padding: 6px; }
    .tabs-container {
      flex: 1 1 auto;
      margin-right: 48px;
      overflow: visible;
    }
    /* Retain the tabs' intrinsic height while removing them from focus/accessibility. */
    .search-expanded .tabs-container { visibility: hidden; }
    .search-wrapper {
      position: absolute;
      left: calc(100% - 51px);
      right: 6px;
      margin: 0;
      padding: 0;
      border: 0;
      transition: left .24s ease;
    }
    .search-expanded .search-wrapper { left: 6px; }
  }
  @media (prefers-reduced-motion: reduce) {
    .search-wrapper { transition: none; }
  }
</style>
