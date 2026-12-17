<script>
    import { fade } from "../../utils/motion.js";
    import LayoutGrid from "lucide-svelte/icons/layout-grid";
    import LayoutList from "lucide-svelte/icons/list";
    import { createEventDispatcher } from "svelte";
    import { t } from "../../utils/i18n.js";

    export let condensedView = false;
    export let swipeIndicator = false;
    export let swipeDirection = "";

    const dispatch = createEventDispatcher();

    function selectView(nextCondensedView) {
        if (nextCondensedView !== condensedView) dispatch("toggle");
    }
</script>

{#if swipeIndicator}
    <div class="swipe-indicator {swipeDirection}" in:fade={{ duration: 150 }} aria-hidden="true">
        {#if swipeDirection === "left"}
            <LayoutList size={24} />
            {t("view.tableView")}
        {:else}
            <LayoutGrid size={24} />
            {t("view.cardView")}
        {/if}
    </div>
{/if}

<div class="view-toggle" role="group" aria-label="Incident display mode">
    <button
        class:active={!condensedView}
        type="button"
        on:click={() => selectView(false)}
        aria-pressed={!condensedView}
        aria-label={t("view.expandToCardView")}
    >
        <LayoutGrid size={17} />
        <span>{t("view.cards")}</span>
    </button>
    <button
        class:active={condensedView}
        type="button"
        on:click={() => selectView(true)}
        aria-pressed={condensedView}
        aria-label={t("view.condenseToTableView")}
    >
        <LayoutList size={17} />
        <span>{t("view.table")}</span>
    </button>
</div>

<style>
    .swipe-indicator {
        position: fixed;
        top: 50%;
        z-index: 90;
        display: flex;
        flex-direction: column;
        align-items: center;
        gap: 6px;
        padding: 16px 20px;
        transform: translateY(-50%);
        border-radius: var(--radius-lg);
        background: var(--bg-surface);
        box-shadow: var(--shadow-md);
        font-size: 0.8125rem;
        font-weight: 600;
        pointer-events: none;
    }

    .swipe-indicator.left { right: 20px; }
    .swipe-indicator.right { left: 20px; }

    .view-toggle {
        display: flex;
        flex: none;
        gap: 2px;
        padding: 2px;
        border-radius: 10px;
        background: var(--fill);
    }

    button {
        position: relative;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        min-height: 32px;
        padding: 0 12px;
        border: 0;
        border-radius: 8px;
        background: transparent;
        color: var(--text-main);
        font-size: 0.8125rem;
        font-weight: 500;
        cursor: pointer;
        transition: background 0.18s ease;
    }

    button::after { content: ""; position: absolute; inset: -6px 0; }
    button:hover:not(.active) { background: var(--hover-bg); }
    button.active { background: var(--segment-active); box-shadow: var(--shadow-sm); font-weight: 600; }

    @media (max-width: 650px) {
        button { width: 44px; padding: 0; }
        button span {
            position: absolute;
            width: 1px;
            height: 1px;
            overflow: hidden;
            clip-path: inset(50%);
        }
    }
</style>
