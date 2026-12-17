<script>
    // Severity, description and dispatch notes, shared by the card and list views.
    import ChevronDown from "lucide-svelte/icons/chevron-down";
    import Layers from "lucide-svelte/icons/layers-2";
    import { animateHeight } from "../../utils/animateHeight.js";
    import { slide } from "../../utils/motion.js";
    import { highlightFuzzy, truncateDescription } from "../../utils/helpers.js";
    import { t } from "../../utils/i18n.js";

    export let post;
    export let searchQuery = "";
    export let onToggleDescription = () => {};

    let showDispatchDetails = false;

    $: severity = post.severity >= 1 && post.severity <= 5 ? post.severity : null;
    $: duplicates = post.duplicates ?? [];
    $: mergedNote = duplicates.length === 1 && duplicates[0].patrol
        ? t("merged.patrol")
        : duplicates.length ? t("merged.count", { count: duplicates.length + 1 }) : "";
    $: description = post.showFullDescription ? post.description : truncateDescription(post.description);
</script>

{#if severity}
    <p class="severity-inline-badge" style="--severity-color: var(--severity-{severity})">
        <span class="severity-score" aria-hidden="true">{severity}</span>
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

{#if mergedNote}
    <p class="merged-note"><Layers size={14} aria-hidden="true" />{mergedNote}</p>
{/if}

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
            <!-- A long log scrolls in place, so opening it never stretches the card. -->
            <!-- svelte-ignore a11y_no_noninteractive_tabindex -->
            <div
                class="dispatch-log"
                role="region"
                aria-label={t("actions.dispatchDetails")}
                tabindex="0"
                transition:slide={{ duration: 200 }}
            >
                <ul>
                    {#each post.details as detail}
                        <li>{detail}</li>
                    {/each}
                </ul>
            </div>
        {/if}
    </div>
{/if}

<style>
    .severity-inline-badge {
        display: flex;
        align-items: center;
        gap: 6px;
        width: fit-content;
        margin: 0 0 8px;
        padding: 3px 9px 3px 3px;
        border: 1px solid color-mix(in srgb, var(--severity-color) 45%, transparent);
        border-radius: 10px;
        background: var(--bg-surface);
        color: var(--severity-color);
        font-size: 0.6875rem;
        font-weight: 700;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }

    .severity-score {
        display: grid;
        place-items: center;
        min-width: 18px;
        height: 18px;
        border-radius: 7px;
        background: var(--severity-color);
        color: var(--bg-surface);
        font-weight: 800;
        line-height: 1;
    }

    .merged-note {
        display: flex;
        align-items: flex-start;
        gap: 7px;
        margin: 8px 0 0;
        color: var(--text-muted);
        font-size: 0.8125rem;
        line-height: 1.35;
    }

    .merged-note > :global(svg) { flex: none; margin-top: 2px; }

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

    .dispatch-log {
        max-height: 176px;
        overflow-y: auto;
        scrollbar-width: thin;
        border-radius: var(--radius-sm);
        background: var(--bg-surface-elevated);
    }

    .dispatch-log:focus-visible { outline: 2px solid var(--accent-primary); outline-offset: -2px; }

    ul {
        list-style: none;
        margin: 0;
        padding: 0 12px;
        color: var(--text-dark);
        font-size: 0.875rem;
    }

    li { padding: 8px 0; overflow-wrap: anywhere; }
    li + li { border-top: 1px solid var(--border-color); }
</style>
