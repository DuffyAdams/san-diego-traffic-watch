<script>
    // A text field that suggests San Diego County places while typing.
    import { onDestroy } from "svelte";
    import X from "lucide-svelte/icons/x";
    import { findPlaces, placeLabel } from "../../utils/commute.js";
    import { t } from "../../utils/i18n.js";

    export let id;
    export let label;
    export let placeholder = "";
    /** @type {import("../../utils/commute.js").Place | null} */
    export let place = null;

    let input;
    let text = "";
    let shown = null;
    let highlighted = 0;
    /** @type {import("../../utils/commute.js").Place[]} */
    let options = [];
    // idle ──type──▶ searching ──ok──▶ choosing | empty ──pick──▶ idle
    //                    └──fail──▶ failed ──type──▶ searching
    /** @type {"idle" | "searching" | "choosing" | "empty" | "failed"} */
    let status = "idle";
    let timer;
    let controller;

    // Follow changes from outside, such as swapping both ends.
    $: if (place !== shown) {
        shown = place;
        if (place) {
            stop();
            text = placeLabel(place);
            status = "idle";
        }
    }

    export function focus() {
        input.focus();
    }

    function stop() {
        clearTimeout(timer);
        controller?.abort();
    }

    function handleInput() {
        stop();
        place = shown = null;
        if (text.trim().length < 2) {
            status = "idle";
            return;
        }
        if (status !== "choosing") status = "searching";
        timer = setTimeout(search, 180);
    }

    async function search() {
        const request = controller = new AbortController();
        try {
            const found = await findPlaces(text.trim(), request.signal);
            if (request.signal.aborted) return;
            options = found;
            highlighted = 0;
            status = found.length ? "choosing" : "empty";
        } catch {
            if (!request.signal.aborted) status = "failed";
        }
    }

    function choose(option) {
        stop();
        place = shown = option;
        text = placeLabel(option);
        status = "idle";
    }

    function clear() {
        text = "";
        handleInput();
        input.focus();
    }

    function handleKeydown(event) {
        if (status !== "choosing") return;
        if (event.key === "ArrowDown" || event.key === "ArrowUp") {
            event.preventDefault();
            highlighted = (highlighted + (event.key === "ArrowDown" ? 1 : -1) + options.length) % options.length;
        } else if (event.key === "Enter") {
            event.preventDefault();
            choose(options[highlighted]);
        } else if (event.key === "Escape") {
            // Close the list first; the next Escape closes the sheet.
            event.preventDefault();
            event.stopPropagation();
            status = "idle";
        }
    }

    onDestroy(stop);
</script>

<div class="place-field">
    <label for={id}>{label}</label>
    <input
        bind:this={input}
        bind:value={text}
        {id}
        {placeholder}
        type="text"
        role="combobox"
        aria-expanded={status === "choosing"}
        aria-controls="{id}-options"
        aria-autocomplete="list"
        aria-activedescendant={status === "choosing" ? `${id}-${highlighted}` : undefined}
        aria-describedby="{id}-status"
        autocomplete="off"
        autocapitalize="words"
        spellcheck="false"
        enterkeyhint="done"
        maxlength="100"
        on:input={handleInput}
        on:focus={(event) => event.currentTarget.select()}
        on:keydown={handleKeydown}
    />
    {#if text}
        <button class="clear" type="button" on:click={clear} aria-label={t("commute.clear", { field: label })}><X size={14} strokeWidth={2.6} aria-hidden="true" /></button>
    {/if}
</div>

<p id="{id}-status" class="status" class:visible={status === "empty" || status === "failed"} role="status">
    {status === "empty" ? t("commute.noPlace") : status === "failed" ? t("commute.searchFailed") : ""}
</p>

<ul id="{id}-options" role="listbox" aria-label={t("commute.suggestions", { field: label })} hidden={status !== "choosing"}>
    {#if status === "choosing"}
        {#each options as option, i}
            <!-- Arrow keys and Enter in the field drive this list. -->
            <!-- svelte-ignore a11y_click_events_have_key_events -->
            <li
                id="{id}-{i}"
                role="option"
                aria-selected={i === highlighted}
                on:pointerenter={() => (highlighted = i)}
                on:click={() => choose(option)}
            >
                <span>{option.name}</span>
                {#if option.area}<span class="area">{option.area}</span>{/if}
            </li>
        {/each}
    {/if}
</ul>

<style>
    .place-field { position: relative; display: flex; align-items: center; min-height: 50px; }

    label { flex: none; width: 52px; padding-left: 14px; color: var(--text-muted); font-size: 0.9375rem; }

    input {
        flex: 1;
        width: 100%;
        min-width: 0;
        min-height: 50px;
        padding: 0 44px 0 8px;
        border: 0;
        outline: none;
        background: transparent;
        color: var(--text-main);
        /* Below 16px iOS zooms the page when the field is focused. */
        font-size: max(16px, 1rem);
        text-overflow: ellipsis;
    }

    input::placeholder { color: var(--text-muted); opacity: 1; }
    .place-field:focus-within { border-radius: var(--radius-md); box-shadow: inset 0 0 0 2px var(--border-focus); }

    .clear {
        position: absolute;
        right: 12px;
        display: grid;
        place-items: center;
        width: 22px;
        height: 22px;
        min-height: 0;
        padding: 0;
        border: 0;
        border-radius: 50%;
        background: var(--fill);
        color: var(--text-muted);
        cursor: pointer;
    }

    .clear::after { content: ""; position: absolute; inset: -11px; }

    .status { display: none; margin: 0; padding: 0 14px 12px 60px; color: var(--text-muted); font-size: 0.8125rem; }
    .status.visible { display: block; }

    ul { list-style: none; margin: 0; padding: 0 6px 6px; }
    ul[hidden] { display: none; }

    li {
        display: flex;
        flex-direction: column;
        justify-content: center;
        min-height: 48px;
        padding: 6px 10px 6px 54px;
        border-radius: var(--radius-sm);
        line-height: 1.3;
        cursor: pointer;
    }

    li[aria-selected="true"] { background: var(--primary-lightest); }
    .area { color: var(--text-muted); font-size: 0.8125rem; }
    li[aria-selected="true"] .area { color: var(--text-dark); }
</style>
