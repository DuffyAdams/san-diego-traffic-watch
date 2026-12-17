<script>
    import { formatCommentTimestamp } from "../../utils/helpers.js";
    import { t } from "../../utils/i18n.js";
    import Sheet from "../ui/Sheet.svelte";

    export let comments = [];
    export let newComment = "";
    /** @type {"idle" | "submitting" | "failed"} */
    export let status = "idle";
    export let onClose = () => {};
    export let onSubmit = () => {};

    // The draft lives here: feed refreshes re-send the newComment prop, which would
    // otherwise erase whatever the visitor is typing.
    let draft = newComment;
    $: restoreDraft(status);

    function restoreDraft(currentStatus) {
        if (currentStatus === "failed" && !draft) draft = newComment;
    }

    function handleSubmit(event) {
        event.preventDefault();
        if (status === "submitting" || !draft.trim()) return;
        const comment = draft.trim();
        draft = "";
        onSubmit(comment);
    }
</script>

<Sheet
    title={t("comments.title", { count: comments.length })}
    closeLabel={t("actions.closeComments")}
    className="comments-overlay"
    {onClose}
>
    <div class="comments">
        {#if comments.length === 0}
            <p class="no-comments">{t("comments.empty")}</p>
        {:else}
            <ul>
                {#each comments as comment}
                    <li>
                        <div class="comment-meta">
                            <span class="comment-username">{comment.username}</span>
                            <span class="comment-timestamp">{formatCommentTimestamp(comment.timestamp)}</span>
                        </div>
                        <p>{comment.comment}</p>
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
</Sheet>

<style>
    .comments {
        flex: 1;
        min-height: 160px;
        overflow-y: auto;
        overscroll-behavior: contain;
        padding: 0 20px;
    }

    ul { list-style: none; margin: 0; padding: 0; }
    li { padding: 14px 0; }
    li + li { border-top: 1px solid var(--border-color); }
    li p { margin: 2px 0 0; overflow-wrap: anywhere; }

    .comment-meta { display: flex; align-items: baseline; gap: 8px; font-size: 0.8125rem; }
    .comment-username { font-weight: 600; }
    .comment-timestamp { color: var(--text-muted); }

    .no-comments {
        margin: 0;
        padding: 56px 0;
        color: var(--text-muted);
        text-align: center;
    }

    .error-message { margin: 0; padding: 8px 20px 0; color: var(--error-color); font-size: 0.875rem; }

    form {
        display: flex;
        gap: 8px;
        padding: 12px 20px 16px;
    }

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
