import { formatDateKey, t, timestampValue } from "./i18n.js";
import { buildIncidentImagePath, formatTimestamp } from "./helpers.js";

export function fuzzyMatch(query, text) {
  if (!query) return true;
  if (!text) return false;

  const normalizedQuery = query.toLowerCase();
  const normalizedText = text.toLowerCase();
  if (normalizedText.includes(normalizedQuery)) return true;

  return normalizedQuery
    .split(/\s+/)
    .filter(Boolean)
    .every((word) => normalizedText.includes(word));
}

/**
 * Convert an API incident into the UI's post shape while preserving local UI state.
 *
 * @param {Record<string, any>} incident
 * @param {Record<string, any>} [existingPost={}]
 */
export function buildPostFromIncident(incident, existingPost = {}) {
  const timestamp = incident.timestamp || existingPost.timestamp || "";
  const date = formatDateKey(timestamp);

  return {
    id: incident.incident_no ?? existingPost.id,
    compositeId: `${incident.incident_no}-${date}`,
    details: Array.isArray(incident.Details) ? incident.Details : [],
    timestamp,
    time: formatTimestamp(timestamp),
    description: incident.description || t("fallback.descriptionUnavailable"),
    showFullDescription: existingPost.showFullDescription ?? false,
    location: incident.location || t("fallback.unknownLocation"),
    neighborhood: incident.neighborhood || "",
    latitude: incident.latitude ?? null,
    longitude: incident.longitude ?? null,
    image: buildIncidentImagePath(incident.map_filename),
    likes: typeof incident.likes === "number" ? incident.likes : existingPost.likes ?? 0,
    comments: Array.isArray(incident.comments)
      ? incident.comments
      : existingPost.comments ?? [],
    newComment: existingPost.newComment ?? "",
    showComments: existingPost.showComments ?? false,
    type: incident.type || t("fallback.trafficIncident"),
    // Local request states survive background refreshes.
    commentStatus: existingPost.commentStatus ?? "idle",
    likeStatus: existingPost.likeStatus ?? "idle",
    active: Boolean(incident.active),
    severity: incident.severity ?? null,
    // Other dispatch records of the same event, merged into this one.
    duplicates: Array.isArray(incident.duplicates) ? incident.duplicates : [],
    likedByUser:
      typeof incident.liked_by_user === "boolean"
        ? incident.liked_by_user
        : existingPost.likedByUser ?? false,
  };
}

// Preserve unchanged object identities and local state during background refresh.
export function reconcileIncidents(posts, incidents) {
  const byKey = new Map(posts.map((post, index) => [post.compositeId, index]));
  const merged = [...posts];
  const additions = [];
  const absorbed = new Set();
  let replaced = 0;
  let changed = false;

  for (const incident of incidents) {
    if (!incident?.incident_no || !incident.timestamp) continue;
    const key = `${incident.incident_no}-${formatDateKey(incident.timestamp)}`;
    const index = byKey.get(key);
    const previous = index === undefined ? undefined : merged[index];
    // A card already on screen can turn out to repeat this incident. Drop it, and
    // let the incident that takes its place keep an open conversation or draft.
    let predecessor;
    for (const duplicate of incident.duplicates ?? []) {
      const duplicateIndex = byKey.get(`${duplicate.incident_no}-${formatDateKey(duplicate.timestamp)}`);
      if (duplicateIndex === undefined || duplicateIndex === index) continue;
      absorbed.add(merged[duplicateIndex].compositeId);
      predecessor ??= merged[duplicateIndex];
    }
    const next = buildPostFromIncident(incident, previous ?? predecessor);
    // An older poll must not undo an optimistic like while its write is pending.
    if (previous?.likeStatus === "pending") {
      next.likes = previous.likes;
      next.likedByUser = previous.likedByUser;
    }
    if (!previous) {
      byKey.set(key, merged.length);
      merged.push(next);
      additions.push(next);
      if (predecessor) replaced += 1;
      changed = true;
    } else if (Object.keys(next).some((field) =>
      Array.isArray(next[field])
        ? JSON.stringify(next[field]) !== JSON.stringify(previous[field])
        : next[field] !== previous[field],
    )) {
      merged[index] = next;
      changed = true;
    }
  }
  if (!changed && !absorbed.size) return { posts, additions, replaced };
  if (additions.length) merged.sort((a, b) => timestampValue(b.timestamp) - timestampValue(a.timestamp));
  return {
    posts: absorbed.size ? merged.filter((post) => !absorbed.has(post.compositeId)) : merged,
    additions,
    replaced,
  };
}
