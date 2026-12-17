<script>
    import Search from "lucide-svelte/icons/search";
    import X from "lucide-svelte/icons/x";
    import { createEventDispatcher, flushSync } from "svelte";
    import { t } from "../../utils/i18n.js";

    export let value = "";
    export let placeholder = t("search.placeholder");
    export let expanded = false;

    const dispatch = createEventDispatcher();
    let inputRef;
    let toggleRef;

    function handleInput(e) {
        value = e.target.value;
        dispatch("input", value);
    }

    function clearSearch() {
        value = "";
        dispatch("input", value);
        inputRef?.focus();
    }

    function openSearch() {
        // Keep focus inside the touch gesture so mobile keyboards open first tap.
        flushSync(() => { expanded = true; });
        dispatch("activate");
        inputRef?.focus();
    }

    function closeSearch() {
        flushSync(() => { expanded = false; });
        toggleRef?.focus();
    }
</script>

<div class="search-container" class:expanded class:has-value={value.length > 0}>
    <button
        bind:this={toggleRef}
        class="search-toggle"
        type="button"
        aria-label={t("search.ariaLabel")}
        aria-expanded={expanded}
        on:click={openSearch}
    >
        <Search size={20} aria-hidden="true" />
    </button>
    <div class="search-field" inert={!expanded}>
        <input
            bind:this={inputRef}
            type="search"
            class="search-input"
            aria-label={t("search.ariaLabel")}
            {placeholder}
            {value}
            enterkeyhint="search"
            autocomplete="off"
            autocapitalize="off"
            spellcheck="false"
            on:input={handleInput}
            on:keydown={(event) => {
                if (event.key === "Escape") {
                    event.preventDefault();
                    closeSearch();
                }
            }}
        />
        {#if value.length > 0}
            <button class="clear-button" type="button" on:click={clearSearch} aria-label={t("search.clear")}>
                <X size={16} />
            </button>
        {/if}
        <button class="close-button" type="button" on:click={closeSearch} aria-label="Close search">Done</button>
    </div>
</div>

<style>
    .search-container {
        display: flex;
        align-items: center;
        width: 44px;
        height: 44px;
        overflow: hidden;
        border-radius: 10px;
        transition: width 0.24s var(--ease-out), background 0.2s;
    }

    .search-container.expanded { width: 300px; background: var(--fill); }
    .expanded:focus-within { box-shadow: inset 0 0 0 2px var(--border-focus); }

    button {
        height: 44px;
        flex: 0 0 44px;
        display: grid;
        place-items: center;
        padding: 0;
        border: 0;
        border-radius: 10px;
        background: transparent;
        color: var(--accent-primary);
        cursor: pointer;
    }

    .search-container:not(.expanded) .search-toggle:hover { background: var(--hover-bg); }
    .expanded .search-toggle,
    .clear-button { color: var(--text-muted); }
    .close-button { flex-basis: 60px; font-size: 0.9375rem; font-weight: 600; }

    .search-field {
        min-width: 0;
        flex: 1;
        display: flex;
        align-items: center;
        visibility: hidden;
        opacity: 0;
        transition: opacity 0.18s ease;
    }

    .expanded .search-field { visibility: visible; opacity: 1; }

    .search-input {
        flex: 1;
        width: 100%;
        min-width: 0;
        padding: 0;
        border: 0;
        outline: none;
        appearance: none;
        background: transparent;
        color: var(--text-main);
        /* Below 16px iOS zooms the page when the field is focused. */
        font-size: max(16px, 1rem);
    }

    .search-input::-webkit-search-cancel-button { display: none; }
    .search-input::placeholder { color: var(--text-muted); opacity: 1; }
    button:focus-visible { outline: 2px solid var(--accent-primary); outline-offset: -3px; }

    @media (max-width: 650px) {
        .search-container,
        .search-container.expanded { width: 100%; }
    }

    @media (prefers-reduced-motion: reduce) {
        .search-container,
        .search-field { transition: none; }
    }
</style>
