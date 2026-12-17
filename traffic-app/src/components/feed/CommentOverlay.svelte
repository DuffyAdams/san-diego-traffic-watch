<script>
    // The comments of one incident: the back of a flipped card, or in line under
    // an expanded list row (`inline`).
    import { onMount, tick } from "svelte";
    import X from "lucide-svelte/icons/x";
    import { formatCommentTimestamp } from "../../utils/helpers.js";
    import { slide } from "../../utils/motion.js";
    import { t } from "../../utils/i18n.js";

    export let comments = [];
    export let newComment = "";
    /** @type {"idle" | "submitting" | "failed"} */
    export let status = "idle";
    export let inline = false;
    /** Names the incident once its card is turned over. */
    export let subtitle = "";
    export let onClose = () => {};
    export let onSubmit = () => {};

    let panel;
    let list;

    // The draft lives here: feed refreshes re-send the newComment prop, which would
    // otherwise erase whatever the visitor is typing.
    let draft = newComment;
    $: restoreDraft(status);
    $: title = t("comments.title", { count: comments.length });

    function restoreDraft(currentStatus) {
        if (currentStatus === "failed" && !draft) draft = newComment;
    }

    // Focus the panel, not the field, so phones do not open the keyboard unasked.
    onMount(() => panel.focus({ preventScroll: true }));

    async function handleSubmit(event) {
        event.preventDefault();
        if (status === "submitting" || !draft.trim()) return;
        const comment = draft.trim();
        draft = "";
        onSubmit(comment);
        await tick();
        list?.scrollTo({ top: list.scrollHeight });
    }

    function handleKeydown(event) {
        if (event.key !== "Escape") return;
        event.stopPropagation();
        onClose();
    }

    // The card animates its own flip.
    const reveal = (node) => slide(node, { duration: inline ? 200 : 0 });
</script>

<!-- Escape is a shortcut for the close button inside the panel. -->
<!-- svelte-ignore a11y_no_noninteractive_element_interactions -->
<section
    bind:this={panel}
    class="comments-overlay"
    class:inline
    tabindex="-1"
    aria-label={title}
    on:keydown={handleKeydown}
    transition:reveal
>
    <div class="comments-header">
        <div class="comments-title">
            <h4>{title}</h4>
            {#if subtitle}<p>{subtitle}</p>{/if}
        </div>
        <button class="close-comments" type="button" on:click={onClose} aria-label={t("actions.closeComments")}>
            <X size={17} strokeWidth={2.4} aria-hidden="true" />
        </button>
    </div>

    <div class="comments" bind:this={list}>
        {#if comments.length === 0}
            <p class="no-comments">{t("comments.empty")}</p>
        {:else}
            <ul>
                {#each comments as comment}
                    <li>
                        <span class="comment-avatar" aria-hidden="true">{comment.username.charAt(0).toUpperCase()}</span>
                        <div>
                            <div class="comment-meta">
                                <span class="comment-username">{comment.username}</span>
                                <span class="comment-timestamp">{formatCommentTimestamp(comment.timestamp)}</span>
                            </div>
                            <p>{comment.comment}</p>
                        </div>
                    </li>
                {/each}
            </ul>
        {/if}
    </div>

    {#if status === "failed"}
        <p class="error-message" role="alert">{t("comments.submitFailed")}</p>
    {/if}

    <form on:submit={handleSubmit}>
        <input
            type="text"
            bind:value={draft}
            aria-label={t("comments.placeholder")}
            placeholder={t("comments.placeholder")}
            maxlength="150"
            enterkeyhint="send"
            autocomplete="off"
        />
        <button type="submit" disabled={status === "submitting" || !draft.trim()}>
            {t("actions.send")}
        </button>
    </form>
</section>

<style>
    .comments-overlay {
        position: absolute;
        inset: 0;
        z-index: 6;
        display: flex;
        flex-direction: column;
        background: var(--bg-surface);
    }

    .comments-overlay:focus { outline: none; }

    .comments-overlay.inline {
        position: static;
        background: transparent;
    }

    .comments-header {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        padding: 12px 12px 6px 16px;
    }

    .comments-title { min-width: 0; }
    .comments-title p { margin: 0; overflow: hidden; color: var(--text-muted); font-size: 0.8125rem; text-overflow: ellipsis; white-space: nowrap; }

    h4 { margin: 0; font-size: 1rem; font-weight: 600; }

    .close-comments {
        position: relative;
        flex: none;
        display: grid;
        place-items: center;
        width: 30px;
        height: 30px;
        padding: 0;
        border: 0;
        border-radius: 50%;
        background: var(--fill);
        color: var(--text-muted);
        cursor: pointer;
    }

    /* The glyph stays small while the target meets the 44px touch minimum. */
    .close-comments::after { content: ""; position: absolute; inset: -7px; }
    .close-comments:hover { color: var(--text-main); }

    .comments {
        flex: 1;
        min-height: 0;
        overflow-y: auto;
        overscroll-behavior: contain;
        padding: 0 16px;
    }

    .inline .comments { max-height: 320px; }

    ul { list-style: none; margin: 0; padding: 0; }
    li { display: flex; gap: 10px; padding: 8px 0; }
    li > div { flex: 1; min-width: 0; }
    li p { margin: 1px 0 0; overflow-wrap: anywhere; }

    .comment-avatar {
        flex: none;
        display: grid;
        place-items: center;
        width: 28px;
        height: 28px;
        margin-top: 2px;
        border-radius: 9px;
        background: var(--primary-lightest);
        color: var(--accent-primary);
        font-size: 0.8125rem;
        font-weight: 600;
    }

    .comment-meta { display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 8px; font-size: 0.8125rem; }
    .comment-username { font-weight: 600; }
    .comment-timestamp { color: var(--text-muted); }

    .no-comments { margin: 0; padding: 32px 0; color: var(--text-muted); text-align: center; }
    .error-message { margin: 0; padding: 6px 16px 0; color: var(--error-color); font-size: 0.875rem; }

    form { display: flex; gap: 8px; padding: 10px 12px 12px; }

    input {
        flex: 1;
        min-width: 0;
        min-height: 44px;
        padding: 0 14px;
        border: 0;
        border-radius: var(--radius-md);
        background: var(--fill);
        color: var(--text-main);
        /* Below 16px iOS zooms the page when the field is focused. */
        font-size: max(16px, 1rem);
    }

    input::placeholder { color: var(--text-muted); opacity: 1; }

    form button {
        min-height: 44px;
        padding: 0 18px;
        border: 0;
        border-radius: var(--radius-md);
        background: var(--button-bg);
        color: #fff;
        font-weight: 600;
        cursor: pointer;
    }

    form button:hover:not(:disabled) { background: var(--button-hover); }
    form button:disabled { background: var(--fill); color: var(--text-muted); cursor: default; }
</style>
