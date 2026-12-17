<script>
    import { createEventDispatcher, tick } from "svelte";
    import ChevronDown from "lucide-svelte/icons/chevron-down";
    import MapIcon from "lucide-svelte/icons/map";
    import { fade, slide } from "../../utils/motion.js";
    import { highlightFuzzy } from "../../utils/helpers.js";
    import { formatIncidentType, incidentArea, isSigAlert } from "../../utils/incidentAppearance.js";
    import { mapPanTo } from "../../stores/appStore.js";
    import { t } from "../../utils/i18n.js";
    import ActiveStatus from "../shared/ActiveStatus.svelte";
    import IncidentBadge from "../shared/IncidentBadge.svelte";
    import LazyImage from "../shared/LazyImage.svelte";
    import LiveTimestamp from "../shared/LiveTimestamp.svelte";
    import IncidentMiniMap from "../map/IncidentMiniMap.svelte";
    import CommentOverlay from "./CommentOverlay.svelte";
    import IncidentActions from "./IncidentActions.svelte";
    import IncidentDetails from "./IncidentDetails.svelte";

    export let posts = [];
    export let animateFeedEntrance = true;
    export let expandedPostId = null;
    export let searchQuery = "";
    export let darkMode = true;
    export let onSubmitComment = () => {};

    const dispatch = createEventDispatcher();
    let table;

    const hasCoordinates = (post) => post.latitude != null && post.longitude != null;
    const hasImage = (post) => Boolean(post.image) && post.image !== "/maps/";

    function handleRowClick(post) {
        // Closing a row also closes its comments, so they do not reopen with it.
        if (expandedPostId === post.id && post.showComments) {
            dispatch("closeComments", { postId: post.id });
        }
        dispatch("toggleExpand", { postId: post.id });
    }

    function handleShare(event, post) {
        const details = event.currentTarget.closest(".expanded-details");
        dispatch("share", { post, elements: [details.previousElementSibling, details] });
    }

    // Only one row is expanded at a time, so its comment button is the only one.
    async function closeComments(postId) {
        dispatch("toggleComments", { postId });
        await tick();
        table?.querySelector(".comment-button")?.focus({ preventScroll: true });
    }

    function showOnMap(post) {
        mapPanTo.set({ id: post.id, latitude: post.latitude, longitude: post.longitude, incident: post });
        dispatch("goToMap", { postId: post.id });
    }
</script>

<div bind:this={table} class="incidents-table" in:fade={{ duration: animateFeedEntrance ? 200 : 0 }}>
    <div class="table-header" aria-hidden="true">
        <span class="type-cell">{t("table.type")}</span>
        <span class="location-cell">{t("table.location")}</span>
        <span class="time-cell">{t("table.time")}</span>
        <span class="status-cell">{t("table.status")}</span>
    </div>

    {#each posts as post, i (post.compositeId)}
        <button
            class="table-row"
            class:active={post.active}
            class:sig-alert={post.active && isSigAlert(post.type)}
            class:expanded={expandedPostId === post.id}
            type="button"
            aria-expanded={expandedPostId === post.id}
            on:click={() => handleRowClick(post)}
        >
            <span class="type-cell">
                <IncidentBadge type={post.type} size={30} />
                <span class="row-type">{@html highlightFuzzy(formatIncidentType(post.type), searchQuery)}</span>
            </span>
            <span class="location-cell">{@html highlightFuzzy(post.location, searchQuery)}</span>
            <span class="time-cell"><LiveTimestamp timestamp={post.timestamp} /></span>
            <span class="status-cell"><ActiveStatus active={post.active} /></span>
            <span class="row-chevron"><ChevronDown size={18} aria-hidden="true" /></span>
        </button>

        {#if expandedPostId === post.id}
            <div class="expanded-details" transition:slide={{ duration: 200 }}>
                <div class="expanded-content">
                    {#if hasCoordinates(post) || hasImage(post)}
                        <div class="expanded-image">
                            {#if hasCoordinates(post)}
                                <IncidentMiniMap
                                    latitude={post.latitude}
                                    longitude={post.longitude}
                                    type={post.type}
                                    {darkMode}
                                />
                            {:else}
                                <LazyImage src={post.image} alt="Incident location map" priority={i < 3} />
                            {/if}
                        </div>
                    {/if}
                    <div class="expanded-info">
                        {#if incidentArea(post)}
                            <p class="expanded-area">{@html highlightFuzzy(incidentArea(post), searchQuery)}</p>
                        {/if}
                        <IncidentDetails
                            {post}
                            {searchQuery}
                            onToggleDescription={() => dispatch("toggleDescription", { postId: post.id })}
                        />
                        {#if hasCoordinates(post)}
                            <button
                                class="map-button"
                                type="button"
                                on:click={() => showOnMap(post)}
                                aria-label={t("actions.showLocationOnMap", { location: post.location })}
                            >
                                <MapIcon size={17} aria-hidden="true" />
                                {t("actions.showOnMap")}
                            </button>
                        {/if}
                    </div>
                </div>
                <IncidentActions
                    {post}
                    onLike={() => dispatch("like", { postId: post.id })}
                    onToggleComments={() => dispatch("toggleComments", { postId: post.id })}
                    onShare={(event) => handleShare(event, post)}
                />

                {#if post.showComments}
                    <CommentOverlay
                        inline
                        comments={post.comments}
                        newComment={post.newComment}
                        status={post.commentStatus}
                        onClose={() => closeComments(post.id)}
                        onSubmit={(comment) => onSubmitComment({ postId: post.id, comment })}
                    />
                {/if}
            </div>
        {/if}
    {/each}
</div>

<style>
    .incidents-table {
        overflow: hidden;
        border-radius: var(--radius-lg);
        background: var(--bg-surface);
        box-shadow: var(--shadow-sm);
    }

    .table-header,
    .table-row {
        display: grid;
        grid-template-columns: minmax(0, 1.1fr) minmax(0, 1.4fr) minmax(0, 1fr) 84px 18px;
        align-items: center;
        gap: 16px;
        width: 100%;
        padding: 0 16px;
    }

    .table-header {
        min-height: 40px;
        border-bottom: 1px solid var(--border-color);
        color: var(--text-muted);
        font-size: 0.8125rem;
    }

    .table-row {
        position: relative;
        min-height: 56px;
        border: 0;
        background: transparent;
        color: var(--text-main);
        font-size: 0.9375rem;
        text-align: left;
        cursor: pointer;
    }

    .table-row.sig-alert { background: color-mix(in srgb, var(--alert-bg) 12%, var(--bg-surface)); box-shadow: inset 4px 0 var(--alert-bg); }
    .table-row.sig-alert .row-type { color: var(--accent-secondary); }

    .table-row:not(.sig-alert):hover,
    .table-row.expanded:not(.sig-alert) { background: var(--hover-bg); }
    .table-row:focus-visible { outline-offset: -3px; border-radius: var(--radius-sm); }

    /* Inset separators start at the text, like a native list. */
    .table-row:not(:nth-child(2))::before {
        content: "";
        position: absolute;
        inset: 0 0 auto 58px;
        border-top: 1px solid var(--border-color);
    }

    .table-row .type-cell { display: flex; align-items: center; gap: 12px; min-width: 0; }
    .row-type { font-weight: 600; }

    .row-type,
    .location-cell,
    .time-cell {
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .table-row .time-cell { color: var(--text-muted); font-size: 0.8125rem; }

    .row-chevron { display: flex; color: var(--text-muted); transition: transform 0.2s ease; }
    .expanded .row-chevron { transform: rotate(180deg); }

    .expanded-details { overflow: hidden; background: var(--hover-bg); }

    .expanded-content { display: flex; gap: 20px; padding: 4px 16px 12px; }

    .expanded-image {
        flex: 0 0 min(38%, 360px);
        height: 200px;
        overflow: hidden;
        border-radius: var(--radius-md);
    }

    .expanded-info { flex: 1; min-width: 0; }
    .expanded-area { margin: 0 0 8px; color: var(--text-muted); font-size: 0.875rem; }

    .map-button {
        display: flex;
        align-items: center;
        gap: 6px;
        min-height: 44px;
        padding: 0;
        border: 0;
        background: transparent;
        color: var(--accent-primary);
        font-size: 0.875rem;
        cursor: pointer;
    }

    .map-button:hover { text-decoration: underline; text-underline-offset: 3px; }

    @media (max-width: 768px) {
        .table-header { display: none; }

        .table-row {
            grid-template-columns: 30px minmax(0, 1fr) auto 18px;
            grid-template-areas:
                "badge type status chevron"
                "badge place place chevron"
                "badge time time chevron";
            gap: 1px 12px;
            min-height: 76px;
            padding-block: 10px;
        }

        /* The badge and the title sit in separate grid areas on phones. */
        .table-row .type-cell { display: contents; }
        .table-row :global(.incident-badge) { grid-area: badge; }
        .row-type { grid-area: type; }
        .location-cell { grid-area: place; font-size: 0.875rem; }
        .time-cell { grid-area: time; }
        .status-cell { grid-area: status; }
        .row-chevron { grid-area: chevron; }

        .expanded-content { flex-direction: column; gap: 12px; }
        .expanded-image { flex: none; height: 168px; }
    }
</style>
