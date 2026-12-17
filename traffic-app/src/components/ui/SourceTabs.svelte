<script>
    import { createEventDispatcher } from "svelte";
    import CarFront from "lucide-svelte/icons/car-front";
    import Flame from "lucide-svelte/icons/flame";
    import Map from "lucide-svelte/icons/map";
    import Shield from "lucide-svelte/icons/shield";
    import Siren from "lucide-svelte/icons/siren";
    import { t } from "../../utils/i18n.js";

    const dispatch = createEventDispatcher();
    export let activeSource = "CHP";

    const tabs = [
        { value: "CHP", label: t("filters.traffic"), icon: CarFront },
        { value: "SDPD", label: t("filters.sdpd"), icon: Siren },
        { value: "SDSO", label: t("filters.sheriff"), icon: Shield },
        { value: "SDFD", label: t("filters.fire"), icon: Flame },
        { value: "map", label: t("filters.map"), icon: Map },
    ];
</script>

<nav class="source-tabs" aria-label="Incident sources">
    {#each tabs as tab}
        <button
            class="source-tab"
            class:active={activeSource === tab.value}
            type="button"
            aria-pressed={activeSource === tab.value}
            aria-label={tab.label}
            on:click={() => dispatch("changeSource", tab.value)}
        >
            <svelte:component this={tab.icon} size={20} strokeWidth={activeSource === tab.value ? 2.3 : 1.9} />
            <span>{tab.label}</span>
        </button>
    {/each}
</nav>

<style>
    .source-tabs {
        display: flex;
        align-items: center;
        gap: 2px;
        padding: 2px;
        border-radius: 10px;
        background: var(--fill);
    }

    .source-tab {
        min-height: 40px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 7px;
        flex: 1 1 auto;
        padding: 0 14px;
        border: 0;
        border-radius: 8px;
        background: transparent;
        color: var(--text-main);
        font-size: 0.875rem;
        font-weight: 500;
        white-space: nowrap;
        cursor: pointer;
        transition: background 0.18s ease;
    }

    .source-tab :global(svg) { width: 17px; height: 17px; flex: none; }
    .source-tab:hover:not(.active) { background: var(--hover-bg); }
    .source-tab.active { background: var(--segment-active); box-shadow: var(--shadow-sm); font-weight: 600; }

    /* Phones: a native-style tab bar, icon over label, tint marks the selection. */
    @media (max-width: 650px) {
        .source-tabs {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            align-items: stretch;
            gap: 0;
            width: 100%;
            padding: 0;
            border-radius: 0;
            background: transparent;
        }

        .source-tab {
            min-width: 0;
            min-height: 48px;
            flex-direction: column;
            gap: 2px;
            padding: 4px 1px;
            color: var(--text-muted);
            /* Five labels share the width, so growth stops before words break. */
            font-size: min(0.6875rem, 13px);
            line-height: 1.25;
            white-space: normal;
            overflow-wrap: anywhere;
        }

        .source-tab span { max-width: 100%; }
        .source-tab :global(svg) { width: 22px; height: 22px; }
        .source-tab:hover:not(.active) { background: transparent; }
        .source-tab.active { background: transparent; box-shadow: none; color: var(--accent-primary); }
    }
</style>
