/**
 * Utility helper functions for the Traffic App
 */
import { formatDateTime, formatRelativeTimeFromNow, t, toDate } from "./i18n.js";

// Generate a random username for anonymous users
const adjectives = ["Cool", "Happy", "Swift", "Brave", "Clever", "Lucky"];
const nouns = ["Panda", "Tiger", "Eagle", "Fox", "Wolf", "Bear"];

export function generateRandomUsername() {
    const adj = adjectives[Math.floor(Math.random() * adjectives.length)];
    const noun = nouns[Math.floor(Math.random() * nouns.length)];
    const num = Math.floor(Math.random() * 100);
    return `${adj}${noun}${num}`;
}

// Debounce utility
export function debounce(func, wait) {
    let timeout;
    function executedFunction(...args) {
        const later = () => {
            clearTimeout(timeout);
            func(...args);
        };
        clearTimeout(timeout);
        timeout = setTimeout(later, wait);
    }
    executedFunction.cancel = () => clearTimeout(timeout);
    return executedFunction;
}

// Retry utility with exponential backoff
export async function retryWithBackoff(fn, maxRetries = 3, baseDelay = 1000) {
    for (let attempt = 0; attempt <= maxRetries; attempt++) {
        try {
            return await fn();
        } catch (error) {
            if (error && error.name === "AbortError") {
                throw error;
            }
            if (attempt === maxRetries) throw error;
            const delay = baseDelay * Math.pow(2, attempt);
            await new Promise(resolve => setTimeout(resolve, delay));
        }
    }
}

// Format timestamp for display
export function formatTimestamp(timestamp) {
    if (!timestamp) return t("fallback.recent");
    return formatDateTime(timestamp, {
        month: "short",
        day: "numeric",
        hour: "numeric",
        minute: "2-digit",
    });
}

// Format time only (for compact display)
export function formatTimeOnly(timestamp) {
    if (!timestamp) return t("fallback.recent");
    return formatDateTime(timestamp, {
        hour: "numeric",
        minute: "2-digit",
    });
}
export const formatTime = formatTimeOnly;

export function buildIncidentImagePath(mapFilename) {
    if (!mapFilename || typeof mapFilename !== "string") return "";

    const trimmed = mapFilename.trim();
    if (!trimmed) return "";

    return trimmed.startsWith("/maps/") ? trimmed : `/maps/${trimmed}`;
}

// Format comment timestamp (relative time)
export function formatCommentTimestamp(timestamp) {
    if (!timestamp) return "";
    const diff = Date.now() - (toDate(timestamp)?.getTime() ?? 0);

    if (diff < 604800000) {
        return formatRelativeTimeFromNow(timestamp, { style: "short" });
    }

    return formatDateTime(timestamp, {
        month: "short",
        day: "numeric"
    });
}

// Truncate description text
export function truncateDescription(text, length = 200) {
    if (!text) return "";
    if (text.length <= length) return text;

    const lastSpaceIndex = text.lastIndexOf(" ", length);
    const cut = lastSpaceIndex === -1 ? length : lastSpaceIndex;

    return `${text.substring(0, cut).replace(/[\s,;:.]+$/, "")}…`;
}

function escapeHtml(text) {
    return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

// Highlight matched search queries. Matching runs on the raw text and each piece
// is escaped afterwards, so a word like "mark" or "amp" can never match inside
// the markup or entities this function itself produces.
export function highlightFuzzy(text, query) {
    if (!text) return "";
    const phrase = (query || "").trim().toLowerCase();
    if (!phrase) return escapeHtml(text);

    const terms = text.toLowerCase().includes(phrase) ? [phrase] : phrase.split(/\s+/);
    const pattern = [...terms]
        .sort((a, b) => b.length - a.length)
        .map((term) => term.replace(/[-/\\^$*+?.()|[\]{}]/g, "\\$&"))
        .join("|");

    // A single capture group puts the matches at the odd indexes.
    return text
        .split(new RegExp(`(${pattern})`, "gi"))
        .map((part, index) => index % 2
            ? `<mark class="search-highlight">${escapeHtml(part)}</mark>`
            : escapeHtml(part))
        .join("");
}
