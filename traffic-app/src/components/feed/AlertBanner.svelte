<script>
    // SIG Alerts close lanes for 30 minutes or more. Keep an ongoing one at the
    // top once newer, smaller incidents push its card down the feed.
    import ChevronRight from "lucide-svelte/icons/chevron-right";
    import IncidentBadge from "../shared/IncidentBadge.svelte";
    import { formatIncidentType, isSigAlert } from "../../utils/incidentAppearance.js";

    export let posts = [];
    export let onSelect = () => {};

    $: alerts = posts.slice(3).filter((post) =>
        post.active && isSigAlert(post.type) && post.latitude != null && post.longitude != null);
</script>

{#each alerts as post (post.compositeId)}
    <button class="alert-banner" type="button" on:click={() => onSelect(post)}>
        <IncidentBadge type={post.type} size={30} />
        <span><strong>{formatIncidentType(post.type)}</strong> {post.location}</span>
        <ChevronRight size={18} aria-hidden="true" />
    </button>
{/each}

<style>
    .alert-banner {
        display: flex;
        align-items: center;
        gap: 12px;
        width: 100%;
        min-height: 52px;
        margin-bottom: 16px;
        padding: 8px 14px;
        border: 0;
        border-radius: var(--radius-md);
        background: color-mix(in srgb, var(--accent-secondary) 12%, var(--bg-surface));
        color: var(--text-main);
        text-align: left;
        cursor: pointer;
    }

    span { flex: 1; min-width: 0; }
    .alert-banner > :global(svg) { flex: none; color: var(--text-muted); }
</style>
