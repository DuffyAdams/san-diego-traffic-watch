<script>
    import { createEventDispatcher } from "svelte";
    import Accessibility from "lucide-svelte/icons/accessibility";
    import BarChart3 from "lucide-svelte/icons/chart-no-axes-column-increasing";
    import Moon from "lucide-svelte/icons/moon";
    import Sun from "lucide-svelte/icons/sun";
    import sirenLogo from "../../assets/siren-logo.svg";
    import { t } from "../../utils/i18n.js";

    export let showEventCounters = false;
    export let darkMode = true;
    export let accessibilityMode = false;
    export let activeSource = "CHP";

    const dispatch = createEventDispatcher();

    $: accessibilityLabel = t(accessibilityMode ? "header.disableAccessibilityMode" : "header.enableAccessibilityMode");
    $: themeLabel = t(darkMode ? "header.switchToLightMode" : "header.switchToDarkMode");
</script>

<header class="header">
    <div class="header-top">
        <div class="header-brand">
            <img src={sirenLogo} alt="" width="28" height="28" />
            <h1>{t("header.brandTitle")}</h1>
        </div>

        <slot />

        <div class="header-controls">
            <button
                class="control-toggle"
                class:is-active={accessibilityMode}
                on:click={() => dispatch("toggleAccessibilityMode")}
                type="button"
                aria-pressed={accessibilityMode}
                aria-label={accessibilityLabel}
                title={accessibilityLabel}
            >
                <Accessibility size={20} />
            </button>
            <button
                class="control-toggle"
                on:click={() => dispatch("toggleDarkMode")}
                type="button"
                aria-label={themeLabel}
                title={themeLabel}
            >
                {#if darkMode}<Sun size={20} />{:else}<Moon size={20} />{/if}
            </button>
            {#if activeSource !== "map"}
                <button
                    class="control-toggle"
                    class:is-active={showEventCounters}
                    on:click={() => dispatch("toggleEventCounters")}
                    type="button"
                    aria-expanded={showEventCounters}
                    aria-controls="incident-stats"
                    aria-label={t("header.systemDiagnostics")}
                    title={t("header.systemDiagnostics")}
                >
                    <BarChart3 size={20} />
                </button>
            {/if}
        </div>
    </div>
</header>

<style>
    .header {
        position: sticky;
        top: 0;
        z-index: 100;
        padding-top: env(safe-area-inset-top);
        border-bottom: 1px solid var(--border-color);
    }

    /* The blur lives on a pseudo-element: on the header itself it would become the
       containing block for the phone tab bar, which is fixed to the viewport. */
    .header::before {
        content: "";
        position: absolute;
        inset: 0;
        background: var(--bg-bar);
        -webkit-backdrop-filter: saturate(180%) blur(20px);
        backdrop-filter: saturate(180%) blur(20px);
    }

    .header-top {
        position: relative;
        display: flex;
        flex-wrap: wrap;
        align-items: center;
        column-gap: 20px;
        max-width: 1280px;
        min-height: 55px;
        margin: 0 auto;
        padding-inline: max(var(--page-gutter), env(safe-area-inset-left)) max(var(--page-gutter), env(safe-area-inset-right));
    }

    .header-brand { display: flex; align-items: center; gap: 10px; min-width: 0; }
    .header-brand img { flex: none; }

    h1 {
        margin: 0;
        font-size: 1.0625rem;
        font-weight: 600;
        letter-spacing: -0.015em;
        white-space: nowrap;
    }

    .header-controls { display: flex; order: 1; margin-left: auto; margin-right: -10px; }

    .control-toggle {
        width: 44px;
        height: 44px;
        display: grid;
        place-items: center;
        padding: 0;
        border: 0;
        border-radius: var(--radius-sm);
        background: transparent;
        color: var(--accent-primary);
        cursor: pointer;
    }

    .control-toggle:hover { background: var(--hover-bg); }
    .control-toggle.is-active { background: var(--primary-lightest); }
    .control-toggle:focus-visible { outline-offset: -4px; }

    @media (min-width: 1160px) {
        .header-controls { margin-left: 0; }
    }

    @media (max-width: 650px) {
        .header-top { flex-wrap: nowrap; column-gap: 8px; min-height: 47px; }
        h1 { overflow: hidden; text-overflow: ellipsis; }
    }

    @media (max-width: 360px) {
        .header-brand { gap: 6px; }
        .header-brand img { width: 22px; height: 22px; }
        h1 { font-size: 0.9375rem; }
        .control-toggle { width: 40px; }
    }
</style>
