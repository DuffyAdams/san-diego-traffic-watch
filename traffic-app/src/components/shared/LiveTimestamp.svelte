<script>
    import { liveClock } from "../../stores/pageActivity.js";
    import { formatTimeOnly, formatTimestamp } from "../../utils/helpers.js";
    import { formatDateKey, formatRelativeTimeFromNow, t, toDate } from "../../utils/i18n.js";

    export let timestamp;

    $: date = toDate(timestamp);
    $: fullTime = date ? formatTimestamp(timestamp) : t("fallback.recent");
    // The date only matters once an incident is no longer from today.
    $: clockTime = date && formatDateKey(date) === formatDateKey($liveClock) ? formatTimeOnly(timestamp) : fullTime;
    $: relativeTime = date ? formatRelativeTimeFromNow(timestamp, { style: "short", now: $liveClock }) : "";
</script>

<time class="timestamp-container" datetime={date?.toISOString()} title={fullTime}>
    <span class:separated={relativeTime}>{clockTime}</span>{#if relativeTime}{" "}<span>{relativeTime}</span>{/if}
</time>

<style>
    .timestamp-container { font-variant-numeric: tabular-nums; white-space: nowrap; }
    /* The dot belongs to the first part, so a wrapped second line starts clean. */
    .separated::after { content: " ·"; }
</style>
