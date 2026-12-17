<script>
    import { createEventDispatcher } from "svelte";
    import { fade } from "../../utils/motion.js";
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

    export let post;
    export let index = 0;
    export let animateFeedEntrance = true;
    export let searchQuery = "";
    export let darkMode = true;
    export let suspendMiniMaps = false;
    export let onSubmitComment = () => {};

    const dispatch = createEventDispatcher();

    $: hasCoordinates = post.latitude != null && post.longitude != null;
    $: hasImage = Boolean(post.image) && post.image !== "/maps/";
    $: area = incidentArea(post);

    const toggleComments = () => dispatch("toggleComments", { postId: post.id });

    function handleShare(event) {
        dispatch("share", { post, elements: [event.currentTarget.closest(".post")] });
    }

    function showOnMap() {
        mapPanTo.set({ id: post.id, latitude: post.latitude, longitude: post.longitude, incident: post });
        dispatch("goToMap", { postId: post.id });
    }
</script>

<article
    class="post"
    class:active={post.active}
    class:sig-alert={isSigAlert(post.type)}
    in:fade={{ duration: animateFeedEntrance ? 200 : 0 }}
>
    {#if hasCoordinates || hasImage}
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

    <div class="post-info">
        <header class="post-header">
            <IncidentBadge type={post.type} />
            <div class="post-heading">
                <h3>{@html highlightFuzzy(formatIncidentType(post.type), searchQuery)}</h3>
                <div class="post-time"><LiveTimestamp timestamp={post.timestamp} /></div>
            </div>
            {#if post.active}<ActiveStatus active />{/if}
        </header>

        <div class="post-place">
            {#if hasCoordinates}
                <button
                    class="post-location"
                    type="button"
                    on:click={showOnMap}
                    aria-label={t("actions.showLocationOnMap", { location: post.location })}
                >{@html highlightFuzzy(post.location, searchQuery)}</button>
            {:else}
                <span class="post-location">{@html highlightFuzzy(post.location, searchQuery)}</span>
            {/if}
            {#if area}<span class="post-area">{@html highlightFuzzy(area, searchQuery)}</span>{/if}
        </div>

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

    {#if post.showComments}
        <CommentOverlay
            comments={post.comments}
            newComment={post.newComment}
            status={post.commentStatus}
            onClose={toggleComments}
            onSubmit={(comment) => onSubmitComment({ postId: post.id, comment })}
        />
    {/if}
</article>

<style>
    .post {
        display: flex;
        flex-direction: column;
        min-width: 0;
        overflow: hidden;
        border-radius: var(--radius-lg);
        background: var(--bg-surface);
        box-shadow: var(--shadow-sm);
    }

    .post-image-container {
        height: 168px;
        overflow: hidden;
        background: var(--map-placeholder);
    }

    .post-info {
        flex: 1;
        padding: 14px 16px 12px;
    }

    /* Wraps only when the visitor's text size leaves no room for a single row. */
    .post-header { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 12px; }
    .post-header > :global(.active-status) { align-self: flex-start; line-height: 1.5rem; }
    .post-heading { flex: 1 1 8rem; min-width: 0; }

    h3 {
        margin: 0;
        font-size: 1.0625rem;
        font-weight: 600;
        line-height: 1.3;
        letter-spacing: -0.01em;
        overflow-wrap: anywhere;
    }

    .post-time { color: var(--text-muted); font-size: 0.8125rem; }
    .post-time :global(.timestamp-container) { white-space: normal; }
    .post-time :global(.timestamp-container span) { white-space: nowrap; }

    .post-place { margin: 10px 0 8px; overflow-wrap: anywhere; }
    .post-location { display: block; text-align: left; }
    .post-area { display: block; color: var(--text-muted); font-size: 0.8125rem; }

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
</style>
