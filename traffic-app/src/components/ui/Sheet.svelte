<script context="module">
    let sheetCount = 0;
</script>

<script>
    // A modal dialog: bottom sheet on phones, centered panel on larger screens.
    import { onMount } from "svelte";
    import X from "lucide-svelte/icons/x";

    export let title;
    export let closeLabel;
    export let onClose;
    export let className = "";

    const titleId = `sheet-title-${++sheetCount}`;
    let dialog;

    onMount(() => {
        const previousFocus = document.activeElement;
        dialog.showModal();
        return () => {
            dialog.close();
            if (previousFocus instanceof HTMLElement && previousFocus.isConnected) previousFocus.focus();
        };
    });

    function handleCancel(event) {
        // The parent owns visibility; let it unmount the sheet.
        event.preventDefault();
        onClose();
    }
</script>

<!-- Escape (cancel) and the close button are the keyboard equivalents of a backdrop tap. -->
<!-- svelte-ignore a11y_click_events_have_key_events, a11y_no_noninteractive_element_interactions -->
<dialog
    bind:this={dialog}
    class="sheet {className}"
    aria-labelledby={titleId}
    on:cancel={handleCancel}
    on:click={(event) => event.target === dialog && onClose()}
>
    <div class="sheet-content">
        <div class="sheet-header">
            <h2 id={titleId}>{title}</h2>
            <button class="sheet-close" type="button" on:click={onClose} aria-label={closeLabel}>
                <X size={18} strokeWidth={2.4} aria-hidden="true" />
            </button>
        </div>
        <slot />
    </div>
</dialog>

<style>
    .sheet {
        width: min(480px, calc(100vw - 32px));
        max-height: min(720px, calc(100dvh - 32px));
        padding: 0;
        border: 0;
        border-radius: var(--radius-lg);
        color: var(--text-main);
        background: var(--bg-surface);
        box-shadow: var(--shadow-md);
        overflow: hidden;
        animation: sheet-appear 200ms var(--ease-out);
    }

    .sheet[open] { display: flex; }
    .sheet::backdrop { background: rgba(0, 0, 0, 0.4); animation: backdrop-appear 200ms ease; }

    .sheet-content {
        display: flex;
        flex-direction: column;
        flex: 1;
        min-width: 0;
        min-height: 0;
    }

    .sheet-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        padding: 12px 12px 12px 20px;
        border-bottom: 1px solid var(--border-color);
    }

    h2 { margin: 0; font-size: 1.0625rem; font-weight: 600; }

    .sheet-close {
        position: relative;
        width: 30px;
        height: 30px;
        flex: none;
        display: grid;
        place-items: center;
        padding: 0;
        border: 0;
        border-radius: 50%;
        color: var(--text-muted);
        background: var(--fill);
        cursor: pointer;
    }

    /* The glyph stays small while the target meets the 44px touch minimum. */
    .sheet-close::after { content: ""; position: absolute; inset: -7px; }
    .sheet-close:hover { color: var(--text-main); }

    @keyframes sheet-appear {
        from { opacity: 0; transform: scale(0.97); }
    }

    @keyframes sheet-rise {
        from { transform: translateY(100%); }
    }

    @keyframes backdrop-appear {
        from { opacity: 0; }
    }

    @media (max-width: 650px) {
        .sheet {
            width: 100%;
            max-width: 100%;
            max-height: 88dvh;
            margin: auto 0 0;
            padding-bottom: env(safe-area-inset-bottom);
            border-radius: var(--radius-lg) var(--radius-lg) 0 0;
            animation: sheet-rise 320ms var(--ease-out);
        }
    }
</style>
