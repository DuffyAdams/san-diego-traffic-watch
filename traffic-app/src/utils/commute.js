// The visitor's commutes: saved on this device only, and sent to our own server
// in request bodies and a header so addresses never end up in a logged URL.
const STORAGE_KEY = "commute";
/** The server accepts this many at once. */
export const MAX_COMMUTES = 5;

/**
 * @typedef {{ name: string, area: string, lat: number, lon: number }} Place
 * @typedef {{ roads: string[], miles: number, line: [number, number][] }} CommuteRoute
 * @typedef {{ from: Place, to: Place, on: boolean } & CommuteRoute} CommuteChoice
 * @typedef {{ id: number } & CommuteChoice} Commute
 */

const isPlace = (place) =>
  typeof place?.name === "string" && Number.isFinite(place.lat) && Number.isFinite(place.lon);

const isCommute = (saved) =>
  isPlace(saved?.from) && isPlace(saved.to) && Array.isArray(saved.roads) && Array.isArray(saved.line);

/** @returns {Commute[]} */
export function loadCommutes() {
  try {
    // A single saved commute, from before there could be several, still loads.
    return [JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "[]")].flat()
      .filter(isCommute)
      .slice(0, MAX_COMMUTES)
      .map((commute, i) => ({ ...commute, id: i + 1 }));
  } catch {
    return [];
  }
}

/** @param {Commute[]} commutes */
export function saveCommutes(commutes) {
  try {
    if (commutes.length > 0) localStorage.setItem(STORAGE_KEY, JSON.stringify(commutes));
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Storage is full or blocked: the commutes still work until the page closes.
  }
}

/** Replace the commute with this id, or add a new one. @param {Commute[]} commutes @param {CommuteChoice} choice @param {number} [id] */
export function putCommute(commutes, choice, id) {
  if (commutes.some((commute) => commute.id === id)) {
    return commutes.map((commute) => (commute.id === id ? { ...choice, id } : commute));
  }
  return [...commutes, { ...choice, id: Math.max(0, ...commutes.map((commute) => commute.id)) + 1 }];
}

/** Ask for incidents on any of the commutes that are on. @param {Commute[]} commutes @returns {Record<string, string>} */
export function commuteHeaders(commutes) {
  const shown = commutes.filter((commute) => commute.on);
  if (shown.length === 0) return {};
  return {
    "X-Commute": shown
      .map(({ from, to, roads }) => `${from.lat},${from.lon};${to.lat},${to.lon};${roads.join("|")}`)
      .join("~"),
  };
}

async function post(url, body, signal) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok) throw new Error(`Request failed: ${res.status}`);
  return res.json();
}

/** @param {string} text @param {AbortSignal} [signal] @returns {Promise<Place[]>} */
export const findPlaces = (text, signal) => post("/api/places", { text }, signal);

/** @param {Place} from @param {Place} to @param {AbortSignal} [signal] @returns {Promise<CommuteRoute[]>} */
export const findRoutes = (from, to, signal) =>
  post("/api/commute", { from: [from.lat, from.lon], to: [to.lat, to.lon] }, signal);

/**
 * The way back that uses the same freeways, or else the fastest one.
 *
 * @param {CommuteRoute[]} routes
 * @param {string[]} roads
 */
export function returnRoute(routes, roads) {
  const numbers = (list) => list.map((road) => road.replace(/ [NSEW]$/, "")).join("|");
  const back = numbers([...roads].reverse());
  return routes.find((route) => numbers(route.roads) === back) ?? routes[0];
}

/** @param {Place} place */
export const placeLabel = (place) => (place.area ? `${place.name}, ${place.area}` : place.name);
