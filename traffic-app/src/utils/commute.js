// The visitor's commute: saved on this device only, and sent to our own server
// in request bodies and a header so addresses never end up in a logged URL.
const STORAGE_KEY = "commute";

/**
 * @typedef {{ name: string, area: string, lat: number, lon: number }} Place
 * @typedef {{ roads: string[], miles: number, line: [number, number][] }} CommuteRoute
 * @typedef {{ from: Place, to: Place, on: boolean } & CommuteRoute} Commute
 */

const isPlace = (place) =>
  typeof place?.name === "string" && Number.isFinite(place.lat) && Number.isFinite(place.lon);

/** @returns {Commute | null} */
export function loadCommute() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? "null");
    return isPlace(saved?.from) && isPlace(saved.to) && Array.isArray(saved.roads) && Array.isArray(saved.line)
      ? saved
      : null;
  } catch {
    return null;
  }
}

/** @param {Commute | null} commute */
export function saveCommute(commute) {
  try {
    if (commute) localStorage.setItem(STORAGE_KEY, JSON.stringify(commute));
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    // Storage is full or blocked: the commute still works until the page closes.
  }
}

/** @param {Commute | null} commute @returns {Record<string, string>} */
export function commuteHeaders(commute) {
  if (!commute) return {};
  const { from, to, roads } = commute;
  return { "X-Commute": `${from.lat},${from.lon};${to.lat},${to.lon};${roads.join("|")}` };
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
