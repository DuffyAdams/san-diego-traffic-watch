<script>
    import { onDestroy } from "svelte";
    import ArrowUpDown from "lucide-svelte/icons/arrow-up-down";
    import Check from "lucide-svelte/icons/check";
    import Sheet from "../ui/Sheet.svelte";
    import PlaceField from "./PlaceField.svelte";
    import { findRoutes, returnRoute } from "../../utils/commute.js";
    import { t } from "../../utils/i18n.js";

    /** The one to edit, or null to add one. @type {import("../../utils/commute.js").Commute | null} */
    export let commute = null;
    export let onClose = () => {};
    /** @type {(commute: import("../../utils/commute.js").CommuteChoice) => void} */
    export let onSave = () => {};
    export let onRemove = () => {};

    let from = commute?.from ?? null;
    let to = commute?.to ?? null;
    /** @type {import("../../utils/commute.js").CommuteRoute[]} */
    let routes = [];
    let choice = 0;
    // The roads to select once routes arrive: the saved ones, or those just swapped.
    let preferred = commute?.roads ?? null;
    let swapped = false;

    // idle ──both places──▶ planning ──ok──▶ ready | none
    //                           └──fail──▶ failed ──Try again──▶ planning
    /** @type {"idle" | "planning" | "ready" | "none" | "failed"} */
    let status = "idle";
    let controller;

    $: plan(from, to);

    async function plan(start, end) {
        controller?.abort();
        if (!start || !end) {
            status = "idle";
            routes = [];
            return;
        }
        const request = controller = new AbortController();
        status = "planning";
        try {
            const found = await findRoutes(start, end, request.signal);
            if (request.signal.aborted) return;
            routes = found;
            const match = preferred && found.length
                ? swapped ? found.indexOf(returnRoute(found, preferred)) : found.findIndex((route) => route.roads.join() === preferred.join())
                : 0;
            choice = Math.max(0, match);
            status = found.length ? "ready" : "none";
        } catch {
            if (!request.signal.aborted) status = "failed";
        }
    }

    function swap() {
        preferred = routes[choice]?.roads ?? null;
        swapped = true;
        [from, to] = [to, from];
    }

    function save() {
        if (status === "ready") onSave({ from, to, on: true, ...routes[choice] });
    }

    onDestroy(() => controller?.abort());
</script>

<Sheet title={t(commute ? "commute.editTitle" : "commute.newTitle")} closeLabel={t("commute.close")} {onClose} className="commute-sheet">
    <form class="commute-form" on:submit|preventDefault={save}>
        <div class="body">
            <div class="places">
                <div class="fields">
                    <PlaceField id="commute-from" label={t("commute.from")} placeholder={t("commute.fromHint")} bind:place={from} />
                    <hr />
                    <PlaceField id="commute-to" label={t("commute.to")} placeholder={t("commute.toHint")} bind:place={to} />
                </div>
                {#if from && to}
                    <button class="swap" type="button" on:click={swap} aria-label={t("commute.reverse")}>
                        <ArrowUpDown size={18} aria-hidden="true" />
                    </button>
                {/if}
            </div>

            <div class="result" aria-live="polite">
                {#if status === "planning" && routes.length === 0}
                    <p>{t("commute.planning")}</p>
                {:else if status === "none"}
                    <p>{t("commute.noRoute")}</p>
                {:else if status === "failed"}
                    <p>{t("commute.planFailed")} <button class="retry" type="button" on:click={() => plan(from, to)}>{t("commute.retry")}</button></p>
                {/if}
            </div>

            {#if routes.length > 0 && from && to}
                <fieldset class:stale={status === "planning"}>
                    <legend>{t(routes.length > 1 ? "commute.pickRoute" : "commute.route")}</legend>
                    {#each routes as route, i}
                        <label>
                            <input type="radio" name="route" value={i} bind:group={choice} />
                            <span class="roads">{route.roads.join(", ")}</span>
                            <span class="miles">{t("commute.miles", { miles: route.miles })}</span>
                            <Check size={18} strokeWidth={2.6} aria-hidden="true" />
                        </label>
                    {/each}
                </fieldset>
            {/if}

            <p class="privacy">{t("commute.privacy")}</p>
        </div>

        <div class="actions">
            <button class="save" type="submit" disabled={status !== "ready"}>{t("commute.save")}</button>
            {#if commute}<button class="remove" type="button" on:click={onRemove}>{t("commute.remove")}</button>{/if}
        </div>
    </form>
</Sheet>

<style>
    .commute-form { display: flex; flex-direction: column; flex: 1; min-height: 0; }
    .body { flex: 1; min-height: 0; overflow-y: auto; padding: 16px 20px 4px; }

    .places { display: flex; align-items: center; gap: 4px; }

    .fields {
        flex: 1;
        min-width: 0;
        border-radius: var(--radius-md);
        background: var(--bg-surface-elevated);
    }

    hr { height: 1px; margin: 0 0 0 14px; border: 0; background: var(--border-color); }

    .swap {
        flex: none;
        display: grid;
        place-items: center;
        width: 44px;
        height: 44px;
        margin-right: -12px;
        padding: 0;
        border: 0;
        border-radius: 10px;
        background: transparent;
        color: var(--accent-primary);
        cursor: pointer;
    }

    .swap:hover { background: var(--hover-bg); }

    p { margin: 0; color: var(--text-muted); }
    .result p { padding: 14px 2px 0; }
    .retry { min-height: 44px; padding: 0 6px; border: 0; background: none; color: var(--accent-primary); cursor: pointer; }

    fieldset {
        min-width: 0;
        margin: 18px 0 0;
        padding: 0;
        border: 0;
        transition: opacity 0.15s ease;
    }

    fieldset.stale { opacity: 0.5; }
    legend { padding: 0 2px 6px; color: var(--text-muted); font-size: 0.8125rem; }

    label {
        position: relative;
        display: flex;
        align-items: center;
        gap: 10px;
        min-height: 48px;
        padding: 8px 14px;
        background: var(--bg-surface-elevated);
        cursor: pointer;
    }

    label:first-of-type { border-radius: var(--radius-md) var(--radius-md) 0 0; }
    label:last-of-type { border-radius: 0 0 var(--radius-md) var(--radius-md); }
    label:only-of-type { border-radius: var(--radius-md); }
    label + label { border-top: 1px solid var(--border-color); }
    label:has(:focus-visible) { outline: 3px solid var(--border-focus); outline-offset: -3px; }

    label input { position: absolute; opacity: 0; }
    label > :global(svg) { flex: none; color: var(--accent-primary); visibility: hidden; }
    label:has(:checked) > :global(svg) { visibility: visible; }
    .roads { flex: 1; min-width: 0; font-weight: 500; }
    .miles { color: var(--text-muted); font-size: 0.875rem; font-variant-numeric: tabular-nums; }

    .privacy { padding: 14px 2px 12px; font-size: 0.8125rem; }

    .actions { display: flex; flex-direction: column; gap: 4px; padding: 8px 20px 16px; }

    .actions button { min-height: 48px; border: 0; border-radius: var(--radius-md); font-weight: 600; cursor: pointer; }
    .save { background: var(--button-bg); color: #fff; }
    .save:hover:not(:disabled) { background: var(--button-hover); }
    .save:disabled { background: var(--fill); color: var(--text-muted); cursor: default; }
    .remove { background: transparent; color: var(--error-color); }
</style>
