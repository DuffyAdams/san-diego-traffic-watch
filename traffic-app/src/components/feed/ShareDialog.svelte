<script>
    import { onMount } from "svelte";
    import { createShareImage } from "../../utils/shareImage.js";
    import { t } from "../../utils/i18n.js";
    import Sheet from "../ui/Sheet.svelte";

    export let post;
    export let elements;
    export let onClose;

    let file;
    let previewUrl = "";
    // Two independent machines, each with its own message, so a failed share
    // attempt cannot hide the image failure (or the reverse):
    //   image: preparing ──▶ ready | failed
    //   share: idle ──click──▶ sharing ──▶ (dialog closes) | idle (user cancelled) | failed
    /** @type {"preparing" | "ready" | "failed"} */
    let imageStatus = "preparing";
    /** @type {"idle" | "sharing" | "failed"} */
    let shareStatus = "idle";
    const url = window.location.origin;
    $: text = t("share.incidentSummary", {
        description: post.description,
        location: post.location,
    });

    onMount(() => {
        let disposed = false;
        createShareImage(elements, post.id).then((image) => {
            if (disposed) return;
            file = image;
            previewUrl = URL.createObjectURL(file);
            imageStatus = "ready";
        }).catch(() => {
            if (!disposed) imageStatus = "failed";
        });
        return () => {
            disposed = true;
            if (previewUrl) URL.revokeObjectURL(previewUrl);
        };
    });

    async function share() {
        if (shareStatus === "sharing") return;
        shareStatus = "sharing";
        try {
            if (navigator.share) {
                await navigator.share({ title: t("app.name"), text, url });
            } else {
                const twitterUrl = `https://twitter.com/intent/tweet?text=${encodeURIComponent(text)}&url=${encodeURIComponent(url)}`;
                window.open(twitterUrl, "_blank", "noopener,noreferrer");
            }
            shareStatus = "idle";
            onClose();
        } catch (cause) {
            // Dismissing the native share sheet is a cancel, not a failure.
            shareStatus = cause?.name === "AbortError" ? "idle" : "failed";
        }
    }

</script>

<Sheet title={t("share.title")} closeLabel={t("share.close")} {onClose}>
    <div class="share-body">
        {#if imageStatus === "preparing"}
            <p role="status">{t("share.preparing")}</p>
        {:else if imageStatus === "ready"}
            <img class="share-preview" src={previewUrl} alt={t("share.previewAlt", { location: post.location })} />
        {:else}
            <p role="alert">{t("share.imageFailed")}</p>
        {/if}
        {#if shareStatus === "failed"}<p role="alert">{t("share.shareFailed")}</p>{/if}
    </div>
    <div class="share-actions">
        {#if imageStatus === "ready"}<a href={previewUrl} download={file.name}>{t("share.download")}</a>{/if}
        <button on:click={share} disabled={shareStatus === "sharing"} type="button">{t("actions.share")}</button>
    </div>
</Sheet>

<style>
    .share-body { flex: 1; min-height: 120px; overflow-y: auto; padding: 16px 20px; }
    p { margin: 0; color: var(--text-muted); }
    p[role="alert"] { color: var(--error-color); }
    .share-preview {
        display: block;
        width: 100%;
        max-height: 56dvh;
        object-fit: contain;
        border-radius: var(--radius-md);
        outline: 1px solid var(--border-color);
    }
    .share-actions { display: flex; gap: 8px; padding: 0 20px 16px; }
    button, a {
        flex: 1;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-height: 44px;
        padding: 0 14px;
        border: 0;
        border-radius: var(--radius-md);
        background: var(--fill);
        color: var(--accent-primary);
        font-weight: 600;
        text-decoration: none;
        cursor: pointer;
    }
    button { background: var(--button-bg); color: #fff; }
    button:hover:not(:disabled) { background: var(--button-hover); }
    button:disabled { opacity: 0.6; cursor: wait; }
</style>
