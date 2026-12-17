<script>
    // Sits above the traffic feed: an invitation until a commute is saved, then a
    // summary of it with a switch between "my route" and the whole county.
    import ArrowUpDown from "lucide-svelte/icons/arrow-up-down";
    import ChevronRight from "lucide-svelte/icons/chevron-right";
    import Route from "lucide-svelte/icons/route";
    import { t } from "../../utils/i18n.js";

    /** @type {import("../../utils/commute.js").Commute | null} */
    export let commute = null;
    export let reversing = false;
    export let onEdit = () => {};
    export let onReverse = () => {};
    export let onToggle = () => {};
</script>

<div class="commute-bar" class:on={commute?.on}>
    <button class="summary" type="button" on:click={onEdit} aria-label={commute ? t("commute.edit", { from: commute.from.name, to: commute.to.name }) : undefined}>
        <span class="icon"><Route size={20} aria-hidden="true" /></span>
        <span class="text" class:on-route={commute}>
            {#if commute}
                <strong>{commute.from.name} <span aria-hidden="true">→</span> {commute.to.name}</strong>
                <span>{t("commute.via", { roads: commute.roads.slice(0, 3).join(", "), miles: commute.miles })}</span>
            {:else}
                <strong>{t("commute.add")}</strong>
                <span>{t("commute.invitation")}</span>
            {/if}
        </span>
        {#if !commute}<ChevronRight size={18} aria-hidden="true" />{/if}
    </button>
    {#if commute}
        <button class="reverse" type="button" disabled={reversing} on:click={onReverse} aria-label={t("commute.reverse")} title={t("commute.reverse")}>
            <ArrowUpDown size={18} aria-hidden="true" />
        </button>
        <button class="switch" type="button" role="switch" aria-checked={commute.on} aria-label={t("commute.toggle")} on:click={onToggle}>
            <span></span>
        </button>
    {/if}
</div>

<style>
    .commute-bar {
        display: flex;
        align-items: center;
        gap: 4px;
        min-height: 60px;
        margin-bottom: 16px;
        padding-right: 14px;
        border-radius: var(--radius-lg);
        background: var(--bg-surface);
        box-shadow: var(--shadow-sm);
    }

    button { border: 0; background: transparent; color: inherit; cursor: pointer; }

    .summary {
        flex: 1;
        display: flex;
        align-items: center;
        gap: 12px;
        min-width: 0;
        min-height: 60px;
        padding: 8px 4px 8px 14px;
        border-radius: var(--radius-lg);
        text-align: left;
    }

    .summary > :global(svg) { flex: none; color: var(--text-muted); }
    .summary:hover strong { text-decoration: underline; text-underline-offset: 3px; }

    .icon {
        flex: none;
        display: grid;
        place-items: center;
        width: 36px;
        height: 36px;
        border-radius: 10px;
        background: var(--fill);
        color: var(--text-muted);
    }

    .on .icon, .commute-bar:not(:has(.switch)) .icon { background: var(--button-bg); color: #fff; }

    .text { flex: 1; min-width: 0; }
    .text > * { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .text strong { font-weight: 600; line-height: 1.3; }
    .text strong span { color: var(--text-muted); }
    .text > span { color: var(--text-muted); font-size: 0.8125rem; }

    .reverse {
        flex: none;
        display: grid;
        place-items: center;
        width: 44px;
        height: 44px;
        padding: 0;
        border-radius: 10px;
        color: var(--accent-primary);
    }

    .reverse:hover:not(:disabled) { background: var(--hover-bg); }
    .reverse:disabled { opacity: 0.5; cursor: wait; }

    .switch {
        position: relative;
        flex: none;
        width: 51px;
        height: 31px;
        margin-left: 4px;
        padding: 2px;
        border-radius: 999px;
        background: var(--switch-off);
        transition: background 0.2s ease;
        --switch-off: #8a8a90;
    }

    .switch::after { content: ""; position: absolute; inset: -7px -4px; }

    .switch span {
        display: block;
        width: 27px;
        height: 27px;
        border-radius: 50%;
        background: #fff;
        box-shadow: 0 2px 6px rgba(0, 0, 0, 0.25);
        transition: transform 0.22s var(--ease-out);
    }

    .switch[aria-checked="true"] { background: #248a3d; }
    .switch[aria-checked="true"] span { transform: translateX(20px); }

    /* Both ends of the trip matter more than keeping them on one line. */
    @media (max-width: 650px) {
        .on-route strong { display: -webkit-box; white-space: normal; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
    }

    /* Larger text needs the second line more than it needs one tidy row. */
    :global(body.accessibility-mode) .text > * { white-space: normal; }
    :global(body.accessibility-mode) .switch { min-height: 31px; }
</style>
