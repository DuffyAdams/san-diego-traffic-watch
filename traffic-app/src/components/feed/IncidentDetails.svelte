<script>
    // Severity, description and dispatch notes, shared by the card and list views.
    import ChevronDown from "lucide-svelte/icons/chevron-down";
    import { animateHeight } from "../../utils/animateHeight.js";
    import { slide } from "../../utils/motion.js";
    import { highlightFuzzy, truncateDescription } from "../../utils/helpers.js";
    import { t } from "../../utils/i18n.js";

    export let post;
    export let searchQuery = "";
    export let onToggleDescription = () => {};

    let showDispatchDetails = false;

    $: severity = post.severity >= 1 && post.severity <= 5 ? post.severity : null;
    $: description = post.showFullDescription ? post.description : truncateDescription(post.description);
</script>

{#if severity}
    <p class="severity-inline-badge" style="--severity-color: var(--severity-{severity})">
        {t("severity.label", { level: t(`severity.${severity}`) })}
    </p>
{/if}

<div use:animateHeight>
    <div class="description">
        {#if post.description}
            <span class="description-text">{@html highlightFuzzy(description, searchQuery)}</span>
            {#if post.description.length > 200}
                <button
                    class="more-button"
                    on:click={onToggleDescription}
                    type="button"
                    aria-expanded={!!post.showFullDescription}
                    aria-label={t(post.showFullDescription ? "actions.collapseDescription" : "actions.expandDescription")}
                >
                    {t(post.showFullDescription ? "actions.less" : "actions.more")}
                </button>
            {/if}
        {:else}
            <span class="no-data">{t("fallback.noDataAvailable")}</span>
        {/if}
    </div>
</div>

{#if post.details?.length > 0}
    <div class="dispatch-details">
        <button
            class="dispatch-toggle"
            class:open={showDispatchDetails}
            type="button"
            aria-expanded={showDispatchDetails}
            on:click={() => (showDispatchDetails = !showDispatchDetails)}
        >
            {t("actions.dispatchDetails")}
            <ChevronDown size={16} aria-hidden="true" />
        </button>
        {#if showDispatchDetails}
            <ul transition:slide={{ duration: 200 }}>
                {#each post.details as detail}
                    <li>{detail}</li>
                {/each}
            </ul>
        {/if}
    </div>
{/if}

<style>
    .severity-inline-badge {
        width: fit-content;
        margin: 0 0 8px;
        padding: 2px 8px;
        border: 0;
        border-radius: 6px;
        background: color-mix(in srgb, var(--severity-color) 13%, transparent);
        color: var(--severity-color);
        font-size: 0.8125rem;
        font-weight: 600;
    }

    .description { display: flow-root; color: var(--text-dark); }
    .description-text { display: block; white-space: pre-wrap; overflow-wrap: anywhere; }
    .no-data { color: var(--text-muted); }

    button {
        display: flex;
        align-items: center;
        min-height: 44px;
        padding: 0;
        border: 0;
        background: transparent;
        color: var(--accent-primary);
        cursor: pointer;
    }

    button:hover { text-decoration: underline; text-underline-offset: 3px; }

    .more-button { min-width: 44px; margin-left: auto; justify-content: flex-end; }

    .dispatch-toggle { gap: 4px; font-size: 0.875rem; }
    .dispatch-toggle :global(svg) { transition: transform 0.2s ease; }
    .dispatch-toggle.open :global(svg) { transform: rotate(180deg); }

    ul {
        list-style: none;
        margin: 0;
        padding: 0 12px;
        border-radius: var(--radius-sm);
        background: var(--bg-surface-elevated);
        color: var(--text-dark);
        font-size: 0.875rem;
    }

    li { padding: 8px 0; overflow-wrap: anywhere; }
    li + li { border-top: 1px solid var(--border-color); }
</style>
