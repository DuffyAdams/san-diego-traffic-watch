<script>
    // Filters chosen in Stats keep narrowing the feed after the panel closes, so
    // they stay visible, and removable, above the results.
    import X from "lucide-svelte/icons/x";
    import { formatIncidentType } from "../../utils/incidentAppearance.js";
    import { t } from "../../utils/i18n.js";

    export let types = new Set();
    export let locations = new Set();
    export let onRemoveType = () => {};
    export let onRemoveLocation = () => {};
    export let onClear = () => {};

    $: chips = [
        ...[...types].map((value) => ({ key: `type:${value}`, name: formatIncidentType(value), remove: () => onRemoveType(value) })),
        ...[...locations].map((value) => ({ key: `location:${value}`, name: value, remove: () => onRemoveLocation(value) })),
    ];
</script>

{#if chips.length > 0}
    <div class="active-filters" role="group" aria-label={t("filters.selectedLabel")}>
        {#each chips as chip (chip.key)}
            <button class="chip" type="button" on:click={chip.remove} aria-label={t("filters.remove", { name: chip.name })}>
                <span>{chip.name}</span>
                <X size={14} strokeWidth={2.4} aria-hidden="true" />
            </button>
        {/each}
        <button class="clear" type="button" on:click={onClear}>{t("filters.clearAll")}</button>
    </div>
{/if}

<style>
    .active-filters { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin-bottom: 16px; }

    button {
        display: flex;
        align-items: center;
        gap: 6px;
        max-width: 100%;
        min-height: 36px;
        border: 0;
        border-radius: 999px;
        font-size: 0.875rem;
        cursor: pointer;
    }

    .chip { padding: 0 12px; background: var(--primary-lightest); color: var(--accent-primary); font-weight: 500; }
    .chip span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .chip :global(svg) { flex: none; }
    .clear { padding: 0 8px; background: transparent; color: var(--accent-primary); }
    button:hover { text-decoration: underline; text-underline-offset: 3px; }
</style>
