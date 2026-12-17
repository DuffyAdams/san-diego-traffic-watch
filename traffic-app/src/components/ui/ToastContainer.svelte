<script>
    import CircleAlert from "lucide-svelte/icons/circle-alert";
    import CircleCheck from "lucide-svelte/icons/circle-check";
    import Info from "lucide-svelte/icons/info";
    import TriangleAlert from "lucide-svelte/icons/triangle-alert";
    import X from "lucide-svelte/icons/x";
    import { fade } from "../../utils/motion.js";
    import { toasts, removeToast } from "../../stores/appStore.js";

    const icons = { info: Info, success: CircleCheck, warning: TriangleAlert, error: CircleAlert };
</script>

<!-- Always present: screen readers only announce changes to a region they already know. -->
<div class="toast-container" role="status" aria-live="polite">
    {#each $toasts as toast (toast.id)}
        <div class="toast toast-{toast.type}" in:fade={{ duration: 180 }} out:fade={{ duration: 140 }}>
            <svelte:component this={icons[toast.type] || Info} size={19} aria-hidden="true" />
            <span class="toast-message">{toast.message}</span>
            <button
                class="toast-close"
                type="button"
                aria-label="Dismiss notification"
                on:click={() => removeToast(toast.id)}
            >
                <X size={16} aria-hidden="true" />
            </button>
        </div>
    {/each}
</div>

<style>
    .toast-container {
        position: fixed;
        top: calc(var(--header-height) + 12px);
        right: var(--page-gutter);
        z-index: 200;
        display: flex;
        flex-direction: column;
        gap: 8px;
        width: min(380px, calc(100vw - 2 * var(--page-gutter)));
        pointer-events: none;
    }

    .toast {
        display: flex;
        align-items: center;
        gap: 10px;
        padding: 4px 4px 4px 14px;
        border: 1px solid var(--border-color);
        border-radius: var(--radius-md);
        background: var(--bg-surface);
        box-shadow: var(--shadow-md);
        font-size: 0.9375rem;
        pointer-events: auto;
    }

    .toast > :global(svg) { flex: none; color: var(--toast-color); }
    .toast-info { --toast-color: var(--accent-primary); }
    .toast-success { --toast-color: var(--accent-success); }
    .toast-warning { --toast-color: var(--accent-warning); }
    .toast-error { --toast-color: var(--error-color); }
    .toast-message { flex: 1; padding: 8px 0; line-height: 1.35; }

    .toast-close {
        width: 44px;
        height: 44px;
        flex: none;
        display: grid;
        place-items: center;
        padding: 0;
        border: 0;
        border-radius: var(--radius-sm);
        background: transparent;
        color: var(--text-muted);
        cursor: pointer;
    }

    .toast-close:hover { color: var(--text-main); }
</style>
