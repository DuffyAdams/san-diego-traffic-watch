<script>
    import { createEventDispatcher, onDestroy, tick } from "svelte";
    import Clock from "lucide-svelte/icons/clock";
    import MapPin from "lucide-svelte/icons/map-pin";
    import Megaphone from "lucide-svelte/icons/megaphone";
    import { fade, motionDuration } from "../../utils/motion.js";
    import { highlightFuzzy } from "../../utils/helpers.js";
    import { formatIncidentType, incidentArea, incidentColor, isSigAlert } from "../../utils/incidentAppearance.js";
    import { mapPanTo } from "../../stores/appStore.js";
    import { t } from "../../utils/i18n.js";
    import ActiveStatus from "../shared/ActiveStatus.svelte";
    import IncidentIcon from "../shared/IncidentIcon.svelte";
    import LazyImage from "../shared/LazyImage.svelte";
    import LiveTimestamp from "../shared/LiveTimestamp.svelte";
    import IncidentMiniMap from "../map/IncidentMiniMap.svelte";
    import CommentOverlay from "./CommentOverlay.svelte";
    import IncidentActions from "./IncidentActions.svelte";
    import IncidentDetails from "./IncidentDetails.svelte";

    export let post;
    export let index = 0;
    export let animateFeedEntrance = true;
    export let searchQuery = "";
    export let darkMode = true;
    export let suspendMiniMaps = false;
    export let onSubmitComment = () => {};

    const dispatch = createEventDispatcher();
    let article;

    $: hasCoordinates = post.latitude != null && post.longitude != null;
    $: hasMedia = hasCoordinates || (Boolean(post.image) && post.image !== "/maps/");
    $: area = incidentArea(post);
    $: sigAlert = isSigAlert(post.type);
    $: ongoingSigAlert = sigAlert && post.active;

    const toggleComments = () => dispatch("toggleComments", { postId: post.id });

    // The card turns edge-on, swaps sides while nothing is visible, and turns back.
    // Two half turns avoid stacking 3D layers over every card's live map.
    let flipped = post.showComments;
    let turn = null;
    $: if (article && post.showComments !== flipped && !turn) flip();

    async function flip() {
        const opening = !flipped;
        const side = opening ? 1 : -1;
        const view = `perspective(${Math.max(1200, article.offsetWidth * 3)}px)`;
        const half = async (from, to, duration, easing) => {
            turn = article.animate(
                { transform: [`${view} rotateY(${from}deg)`, `${view} rotateY(${to}deg)`] },
                { duration: motionDuration(duration), easing, fill: "forwards" },
            );
            await turn.finished;
        };
        try {
            await half(0, 90 * side, 170, "ease-in");
            const edge = turn;
            flipped = opening;
            await tick();
            if (!opening) article.querySelector(".comment-button")?.focus({ preventScroll: true });
            await half(-90 * side, 0, 230, "ease-out");
            edge.cancel();
            turn.cancel();
        } catch {
            return; // The card left the feed mid-turn.
        }
        turn = null;
    }

    onDestroy(() => turn?.cancel());

    function handleShare(event) {
        dispatch("share", { post, elements: [event.currentTarget.closest(".post")] });
    }

    function showOnMap() {
        mapPanTo.set({ id: post.id, latitude: post.latitude, longitude: post.longitude, incident: post });
        dispatch("goToMap", { postId: post.id });
    }
</script>

<article
    bind:this={article}
    class="post"
    class:active={post.active}
    class:sig-alert={sigAlert}
    class:ongoing={ongoingSigAlert}
    class:has-media={hasMedia}
    class:comments-open={flipped}
    in:fade={{ duration: animateFeedEntrance ? 200 : 0 }}
>
    <header class="post-badges" inert={flipped}>
        {#if ongoingSigAlert}
            <Megaphone size={24} aria-hidden="true" />
            <div class="sig-heading">
                <h3>{@html highlightFuzzy(formatIncidentType(post.type), searchQuery)}</h3>
                <p>{t("sigAlert.explanation")}</p>
            </div>
        {:else}
            <h3 class="type-badge" style="--type-color: {incidentColor(post.type)}">
                <IncidentIcon type={post.type} />
                <span>{@html highlightFuzzy(formatIncidentType(post.type), searchQuery)}</span>
            </h3>
        {/if}
        {#if post.active}<ActiveStatus active />{/if}
    </header>

    <div class="post-content" inert={flipped}>
        {#if hasMedia}
            <div class="post-image-container">
                {#if hasCoordinates}
                    <IncidentMiniMap
                        latitude={post.latitude}
                        longitude={post.longitude}
                        type={post.type}
                        {darkMode}
                        deferActivation={suspendMiniMaps}
                    />
                {:else}
                    <LazyImage src={post.image} alt="Incident location map" priority={index < 3} />
                {/if}
            </div>
        {/if}

        <div class="post-body">
            <div class="post-info">
                {#if hasCoordinates}
                    <button
                        class="post-location"
                        type="button"
                        on:click={showOnMap}
                        aria-label={t("actions.showLocationOnMap", { location: post.location })}
                    >
                        <MapPin size={16} aria-hidden="true" />
                        <span>{@html highlightFuzzy(post.location, searchQuery)}</span>
                    </button>
                {:else}
                    <span class="post-location">
                        <MapPin size={16} aria-hidden="true" />
                        <span>{@html highlightFuzzy(post.location, searchQuery)}</span>
                    </span>
                {/if}
                {#if area}<p class="post-area">{@html highlightFuzzy(area, searchQuery)}</p>{/if}
                <p class="post-time"><Clock size={14} aria-hidden="true" /><LiveTimestamp timestamp={post.timestamp} /></p>

                <IncidentDetails
                    {post}
                    {searchQuery}
                    onToggleDescription={() => dispatch("toggleDescription", { postId: post.id })}
                />
            </div>

            <IncidentActions
                {post}
                onLike={() => dispatch("like", { postId: post.id })}
                onToggleComments={toggleComments}
                onShare={handleShare}
            />
        </div>
    </div>

    {#if flipped}
        <CommentOverlay
            comments={post.comments}
            newComment={post.newComment}
            status={post.commentStatus}
            subtitle={`${formatIncidentType(post.type)} · ${post.location}`}
            onClose={toggleComments}
            onSubmit={(comment) => onSubmitComment({ postId: post.id, comment })}
        />
    {/if}
</article>

<style>
    .post {
        position: relative;
        display: flex;
        flex-direction: column;
        min-width: 0;
        overflow: hidden;
        border-radius: var(--radius-lg);
        background: var(--bg-surface);
        box-shadow: var(--shadow-sm);
    }

    /* The back of the card keeps one comfortable size, however long the front is. */
    .comments-open { min-height: 400px; max-height: 480px; }

    .post-content, .post-body { flex: 1; display: flex; flex-direction: column; min-width: 0; }

    .post-image-container {
        height: 184px;
        overflow: hidden;
        background: var(--map-placeholder);
        isolation: isolate;
    }

    .post-info { flex: 1; padding: 14px 16px 12px; }

    /* Badges sit on the map, or above the text when an incident has no map. */
    .post-badges {
        display: flex;
        align-items: flex-start;
        justify-content: space-between;
        gap: 8px;
        padding: 12px 12px 0;
    }

    .has-media:not(.ongoing) .post-badges {
        position: absolute;
        inset: 0 0 auto;
        z-index: 5;
        pointer-events: none;
    }

    h3 { margin: 0; overflow-wrap: anywhere; }

    .type-badge {
        display: flex;
        align-items: center;
        gap: 7px;
        min-width: 0;
        padding: 6px 11px;
        border: 1px solid color-mix(in srgb, var(--type-color) 62%, var(--border-color));
        border-radius: 12px;
        background: var(--bg-surface-elevated);
        box-shadow: var(--shadow-sm);
        font-size: 0.75rem;
        font-weight: 700;
        line-height: 1.35;
        letter-spacing: 0.03em;
        text-transform: uppercase;
    }

    .type-badge :global(svg) { flex: none; }

    .post-location { display: flex; align-items: flex-start; gap: 6px; font-weight: 600; line-height: 1.35; text-align: left; }
    .post-location span { min-width: 0; overflow-wrap: anywhere; }
    .post-location > :global(svg) { flex: none; margin-top: 2px; }

    .post-area, .post-time { margin: 2px 0 0; color: var(--text-muted); font-size: 0.8125rem; }
    .post-area { padding-left: 22px; }
    .post-time { display: flex; align-items: flex-start; gap: 7px; margin: 4px 0 10px; padding-left: 1px; }
    .post-time > :global(svg) { flex: none; margin-top: 2px; }
    .post-time :global(.timestamp-container) { white-space: normal; }
    .post-time :global(.timestamp-container span) { white-space: nowrap; }

    button.post-location {
        position: relative;
        padding: 0;
        border: 0;
        background: transparent;
        color: var(--accent-primary);
        cursor: pointer;
    }

    button.post-location::after { content: ""; position: absolute; inset: -11px -8px; }
    button.post-location:hover { text-decoration: underline; text-underline-offset: 3px; }

    /* A SIG Alert keeps a red outline; while it is ongoing it leads the feed. */
    .sig-alert { box-shadow: 0 0 0 1px var(--accent-secondary), var(--shadow-sm); }

    .ongoing {
        grid-column: 1 / -1;
        background: color-mix(in srgb, var(--alert-bg) 7%, var(--bg-surface));
        box-shadow: 0 0 0 2px var(--alert-bg), 0 6px 24px color-mix(in srgb, var(--alert-bg) 28%, transparent);
    }

    .ongoing .post-badges {
        align-items: center;
        justify-content: flex-start;
        gap: 12px;
        min-height: 64px;
        padding: 8px 16px;
        background: var(--alert-bg);
        color: #fff;
    }

    .ongoing .post-badges > :global(svg) { flex: none; }
    .sig-heading { flex: 1; min-width: 0; }
    .sig-heading h3 { font-size: 1.25rem; font-weight: 700; line-height: 1.2; }
    .sig-heading p { margin: 1px 0 0; font-size: 0.8125rem; line-height: 1.35; }
    .ongoing .post-badges :global(.active-status) { background: #fff; color: var(--alert-bg); }
    .ongoing .post-location { font-size: 1.0625rem; }

    /* The lead card spans the grid, so its map and text sit side by side. */
    @media (min-width: 769px) {
        .ongoing .post-content { flex-direction: row; min-height: 250px; }
        .ongoing .post-image-container { flex: 0 0 46%; height: auto; }
    }
</style>
