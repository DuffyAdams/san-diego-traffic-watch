<script>
    // Scrolling headlines of the most important incidents from every agency.
    import Pause from "lucide-svelte/icons/pause";
    import Play from "lucide-svelte/icons/play";
    import IncidentIcon from "../shared/IncidentIcon.svelte";
    import { formatIncidentType, incidentColor, isSigAlert } from "../../utils/incidentAppearance.js";
    import { withoutRadioCode } from "../../utils/headlines.js";
    import { formatTimeOnly, formatTimestamp } from "../../utils/helpers.js";
    import { formatDateKey, t } from "../../utils/i18n.js";

    export let headlines = [];
    /** @type {"loading" | "ready" | "failed"} */
    export let status = "loading";
    export let onSelect = () => {};

    let paused = false;

    const label = (post) => formatIncidentType(withoutRadioCode(post.type));

    // A headline from last night needs its date, or "10:06 PM" reads as tonight.
    const time = (post) => formatDateKey(post.timestamp) === formatDateKey(new Date())
        ? formatTimeOnly(post.timestamp) : formatTimestamp(post.timestamp);

    // Longer headlines take proportionally longer, so the reading speed stays the same.
    $: characters = headlines.reduce((sum, post) => sum + label(post).length + post.location.length + 24, 0);
    $: duration = Math.max(24, Math.round(characters * 0.17));
</script>

<section class="ticker" class:paused aria-label={t("headlines.label")}>
    <span class="ticker-label" aria-hidden="true">{t("headlines.title")}</span>

    {#if headlines.length > 0}
        <div class="ticker-content">
            <div class="ticker-track" style="--ticker-duration: {duration}s">
                <!-- The second copy makes the loop seamless and is hidden from assistive tech. -->
                {#each [false, true] as copy}
                    <ul class="ticker-group" aria-hidden={copy}>
                        {#each headlines as post (post.compositeId)}
                            <li>
                                <button
                                    type="button"
                                    class:sig-alert={post.active && isSigAlert(post.type)}
                                    style="--type-color: {incidentColor(post.type)}"
                                    tabindex={copy ? -1 : 0}
                                    on:click={() => onSelect(post)}
                                >
                                    <span class="ticker-icon"><IncidentIcon type={post.type} size={14} /></span>
                                    <strong>{label(post)}</strong>
                                    <span>{post.location}</span>
                                    <span class="ticker-time">{time(post)}</span>
                                    {#if post.active}<span class="ticker-active">{t("status.active")}</span>{/if}
                                </button>
                            </li>
                        {/each}
                    </ul>
                {/each}
            </div>
        </div>
        <button
            class="ticker-pause"
            type="button"
            aria-label={t(paused ? "headlines.play" : "headlines.pause")}
            on:click={() => (paused = !paused)}
        >
            <svelte:component this={paused ? Play : Pause} size={15} fill="currentColor" aria-hidden="true" />
        </button>
    {:else if status !== "loading"}
        <p>{t(status === "failed" ? "headlines.unavailable" : "headlines.empty")}</p>
    {/if}
</section>

<style>
    /* Same height in every state, so late headlines never push the feed down. */
    .ticker {
        display: flex;
        align-items: center;
        height: 44px;
        margin-top: 16px;
        overflow: hidden;
        border-radius: var(--radius-md);
        background: var(--bg-surface);
        box-shadow: var(--shadow-sm);
        font-size: 0.875rem;
    }

    .ticker-label {
        flex: none;
        display: flex;
        align-items: center;
        height: 100%;
        padding: 0 14px;
        background: var(--alert-bg);
        color: #fff;
        font-size: 0.75rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }

    p { margin: 0; padding: 0 14px; overflow: hidden; color: var(--text-muted); text-overflow: ellipsis; white-space: nowrap; }

    .ticker-content { flex: 1; min-width: 0; height: 100%; overflow: hidden; }

    .ticker-track {
        display: flex;
        width: max-content;
        min-width: 200%;
        height: 100%;
        animation: ticker-scroll var(--ticker-duration) linear infinite;
    }

    .ticker-group {
        flex: 1 0 auto;
        display: flex;
        align-items: center;
        gap: 12px;
        margin: 0;
        padding: 0 12px 0 0;
        list-style: none;
    }

    li:first-child { padding-left: 12px; }

    li button {
        display: flex;
        align-items: center;
        gap: 7px;
        min-height: 44px;
        padding: 0 6px;
        border: 0;
        background: transparent;
        color: var(--text-main);
        white-space: nowrap;
        cursor: pointer;
    }

    li button:hover strong { text-decoration: underline; text-underline-offset: 3px; }
    li button:focus-visible { outline-offset: -4px; border-radius: var(--radius-sm); }

    .ticker-icon {
        display: grid;
        place-items: center;
        width: 22px;
        height: 22px;
        border-radius: 6px;
        background: var(--type-color);
        color: #fff;
    }

    .ticker-time { color: var(--text-muted); font-variant-numeric: tabular-nums; }
    .ticker-active, .sig-alert strong { color: var(--accent-secondary); font-weight: 700; }

    .ticker-pause {
        flex: none;
        display: grid;
        place-items: center;
        width: 44px;
        height: 44px;
        padding: 0;
        border: 0;
        border-left: 1px solid var(--border-color);
        background: transparent;
        color: var(--text-muted);
        cursor: pointer;
    }

    .ticker-pause:hover { color: var(--text-main); }
    .ticker-pause:focus-visible { outline-offset: -4px; }

    .paused .ticker-track,
    .ticker-track:focus-within { animation-play-state: paused; }

    /* Touch browsers keep :hover after a tap; only a real pointer may pause. */
    @media (hover: hover) and (pointer: fine) {
        .ticker-content:hover .ticker-track { animation-play-state: paused; }
    }

    @keyframes ticker-scroll {
        to { transform: translateX(-50%); }
    }

    /* Without motion the same headlines become a row the visitor swipes. */
    @media (prefers-reduced-motion: reduce) {
        .ticker-content { overflow-x: auto; }
        .ticker-track { animation: none; min-width: 100%; }
        .ticker-group[aria-hidden="true"], .ticker-pause { display: none; }
    }

    :global(body.accessibility-mode) .ticker-content { overflow-x: auto; }
    :global(body.accessibility-mode) .ticker-track { animation: none; min-width: 100%; }
    :global(body.accessibility-mode) .ticker-group[aria-hidden="true"],
    :global(body.accessibility-mode) .ticker-pause { display: none; }

    @media (max-width: 650px) {
        .ticker { margin-top: 12px; }
        .ticker-label { padding: 0 10px; font-size: 0.6875rem; }
    }
</style>
