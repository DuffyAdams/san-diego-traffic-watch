<script>
    // Sits above the traffic feed: an invitation until a commute is saved, then
    // each commute with its own switch. The feed shows whatever is on any of them.
    import ArrowUpDown from "lucide-svelte/icons/arrow-up-down";
    import ChevronRight from "lucide-svelte/icons/chevron-right";
    import Plus from "lucide-svelte/icons/plus";
    import Route from "lucide-svelte/icons/route";
    import { MAX_COMMUTES } from "../../utils/commute.js";
    import { t } from "../../utils/i18n.js";

    /** @typedef {import("../../utils/commute.js").Commute} Commute */

    /** @type {Commute[]} */
    export let commutes = [];
    /** The commute whose way back is being looked up. @type {number | null} */
    export let reversingId = null;
    export let onAdd = () => {};
    /** @type {(commute: Commute) => void} */
    export let onEdit = () => {};
    /** @type {(commute: Commute) => void} */
    export let onReverse = () => {};
    /** @type {(commute: Commute) => void} */
    export let onToggle = () => {};
</script>

<div class="commute-bar">
    {#each commutes as commute (commute.id)}
        {@const ends = { from: commute.from.name, to: commute.to.name }}
        <div class="commute" class:on={commute.on} role="group" aria-label={`${ends.from} to ${ends.to}`}>
            <button class="summary" type="button" on:click={() => onEdit(commute)} aria-label={t("commute.edit", ends)}>
                <span class="icon"><Route size={20} aria-hidden="true" /></span>
                <span class="text">
                    <strong>{ends.from} <span aria-hidden="true">→</span> {ends.to}</strong>
                    <span>{t("commute.via", { roads: commute.roads.slice(0, 3).join(", "), miles: commute.miles })}</span>
                </span>
            </button>
            <button class="reverse" type="button" disabled={reversingId !== null} on:click={() => onReverse(commute)} aria-label={t("commute.reverseOne", ends)} title={t("commute.reverse")}>
                <ArrowUpDown size={18} aria-hidden="true" />
            </button>
            <button class="switch" type="button" role="switch" aria-checked={commute.on} aria-label={t("commute.toggle", ends)} on:click={() => onToggle(commute)}>
                <span></span>
            </button>
        </div>
    {/each}
    {#if commutes.length === 0}
        <button class="summary invitation" type="button" on:click={onAdd}>
            <span class="icon"><Route size={20} aria-hidden="true" /></span>
            <span class="text">
                <strong>{t("commute.add")}</strong>
                <span>{t("commute.invitation")}</span>
            </span>
            <ChevronRight size={18} aria-hidden="true" />
        </button>
    {:else if commutes.length < MAX_COMMUTES}
        <button class="another" type="button" on:click={onAdd}>
            <span><Plus size={18} aria-hidden="true" /></span>
            {t("commute.addAnother")}
        </button>
    {/if}
</div>

<style>
    .commute-bar {
        margin-bottom: 16px;
        border-radius: var(--radius-lg);
        background: var(--bg-surface);
        box-shadow: var(--shadow-sm);
    }

    .commute { position: relative; display: flex; align-items: center; gap: 4px; min-height: 60px; padding-right: 14px; }

    /* Lines between rows start at the text, like a native list. */
    .commute + .commute::before,
    .another::before {
        content: "";
        position: absolute;
        top: 0;
        left: 62px;
        right: 0;
        height: 1px;
        background: var(--border-color);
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

    .invitation { width: 100%; padding-right: 14px; }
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

    .on .icon, .invitation .icon { background: var(--button-bg); color: #fff; }

    .text { flex: 1; min-width: 0; }
    .text > * { display: block; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .text strong { font-weight: 600; line-height: 1.3; }
    .text strong span { color: var(--text-muted); }
    .text > span { color: var(--text-muted); font-size: 0.8125rem; }

    .another {
        position: relative;
        display: flex;
        align-items: center;
        gap: 12px;
        width: 100%;
        min-height: 48px;
        padding: 6px 14px;
        border-radius: 0 0 var(--radius-lg) var(--radius-lg);
        color: var(--accent-primary);
        font-weight: 500;
        text-align: left;
    }

    .another:hover { background: var(--hover-bg); }
    .another span { display: grid; place-items: center; width: 36px; }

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
        .commute strong { display: -webkit-box; white-space: normal; -webkit-box-orient: vertical; -webkit-line-clamp: 2; }
    }

    /* Larger text needs the second line more than it needs one tidy row. */
    :global(body.accessibility-mode) .text > * { white-space: normal; }
    :global(body.accessibility-mode) .switch { min-height: 31px; }
</style>
