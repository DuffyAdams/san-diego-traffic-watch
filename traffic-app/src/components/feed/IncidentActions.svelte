<script>
    // Like, comment and share, shared by the card and list views.
    import Heart from "lucide-svelte/icons/heart";
    import MessageCircle from "lucide-svelte/icons/message-circle";
    import Share from "lucide-svelte/icons/share";
    import { formatNumber, t } from "../../utils/i18n.js";

    export let post;
    export let onLike = () => {};
    export let onToggleComments = () => {};
    /** @type {(event: MouseEvent) => void} */
    export let onShare = () => {};
</script>

<div class="incident-actions">
    <button
        class="like-button"
        class:liked={post.likedByUser}
        class:like-error={post.likeStatus === "failed"}
        aria-busy={post.likeStatus === "pending"}
        aria-pressed={!!post.likedByUser}
        on:click={onLike}
        type="button"
        aria-label={`${t("actions.like")} (${post.likes})`}
    >
        <Heart size={19} fill={post.likedByUser ? "currentColor" : "none"} aria-hidden="true" />
        <span>{post.likes > 0 ? formatNumber(post.likes) : t("actions.like")}</span>
    </button>
    <button
        class="comment-button"
        on:click={onToggleComments}
        type="button"
        aria-label={`${t("actions.comment")} (${post.comments.length})`}
    >
        <MessageCircle size={19} aria-hidden="true" />
        <span>{post.comments.length > 0 ? formatNumber(post.comments.length) : t("actions.comment")}</span>
    </button>
    <button class="share-button" on:click={onShare} type="button">
        <Share size={19} aria-hidden="true" />
        <span>{t("actions.share")}</span>
    </button>
</div>

<style>
    .incident-actions {
        display: flex;
        flex-wrap: wrap;
    }

    button {
        flex: 1 1 0;
        min-width: max-content;
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 7px;
        min-height: 46px;
        padding: 0 8px;
        border: 0;
        background: transparent;
        color: var(--text-muted);
        font-size: 0.875rem;
        font-variant-numeric: tabular-nums;
        cursor: pointer;
    }

    button :global(svg) { transition: color 0.15s; }

    /* Touch browsers keep :hover after a tap; only a real pointer gets a hover state. */
    @media (hover: hover) and (pointer: fine) {
        button:hover { color: var(--text-main); }
    }

    button:focus-visible { outline-offset: -3px; border-radius: var(--radius-sm); }

    /* A like changes the heart and nothing around it. */
    .liked :global(svg) { color: var(--accent-secondary); animation: heart-pop 0.3s var(--ease-out); }
    .like-error :global(svg) { color: var(--accent-secondary); animation: error-shake 0.35s; }

    @keyframes heart-pop {
        40% { transform: scale(1.25); }
    }

    @keyframes error-shake {
        25% { transform: translateX(-4px); }
        75% { transform: translateX(4px); }
    }
</style>
