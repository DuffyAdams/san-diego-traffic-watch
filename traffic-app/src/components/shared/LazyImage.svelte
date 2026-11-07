<script>
    // Defer image loading until the element approaches the viewport.
    import { onMount } from "svelte";

    export let src;
    export let alt = "";
    export let className = "";
    export let priority = false;

    // deferred ──near viewport (or priority)──▶ loading ──▶ loaded | failed
    // A new `src` restarts at loading, so a previous result never sticks.
    /** @type {"deferred" | "loading" | "loaded" | "failed"} */
    let status = priority ? "loading" : "deferred";
    let placeholder;
    let observer;
    let currentSrc = src;

    $: if (src !== currentSrc) {
        currentSrc = src;
        if (status !== "deferred") status = "loading";
    }

    onMount(() => {
        if (status !== "deferred" || !placeholder) return;
        observer = new IntersectionObserver(
            (entries) => {
                if (!entries.some((entry) => entry.isIntersecting)) return;
                status = "loading";
                observer.disconnect();
                observer = null;
            },
            {
                rootMargin: "50px", // Start loading 50px before element enters viewport
                threshold: 0.1,
            }
        );
        observer.observe(placeholder);

        return () => observer?.disconnect();
    });
</script>

{#if status === "deferred"}
    <!-- Placeholder while not in view -->
    <div
        bind:this={placeholder}
        class="image-placeholder {className}"
    ></div>
{:else if status === "failed"}
    <!-- A failed map image falls back to the placeholder, not a broken-image icon. -->
    <div class="image-placeholder {className}" role="img" aria-label={alt}></div>
{:else}
    <div class="image-shell {className}" class:loaded={status === "loaded"}>
        <img
            {src}
            {alt}
            class="lazy-image"
            class:loaded={status === "loaded"}
            on:load={() => (status = "loaded")}
            on:error={() => (status = "failed")}
        />
        {#if status === "loading"}
            <div class="image-loading-overlay"></div>
        {/if}
    </div>
{/if}

<style>
    .image-shell {
        position: relative;
        width: 100%;
        height: 100%;
        overflow: hidden;
        border-radius: inherit;
        background: #0f172a;
    }

    .lazy-image {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
        filter: blur(18px);
        transform: scale(1.04);
        opacity: 0.72;
        transition:
            filter 280ms ease,
            opacity 280ms ease,
            transform 280ms ease;
    }

    .lazy-image.loaded {
        filter: blur(0);
        transform: scale(1);
        opacity: 1;
    }

    .image-loading-overlay {
        position: absolute;
        inset: 0;
        background: linear-gradient(
            90deg,
            rgba(255, 255, 255, 0.04) 0%,
            rgba(255, 255, 255, 0.12) 50%,
            rgba(255, 255, 255, 0.04) 100%
        );
        background-size: 200% 100%;
        animation: shimmer 1.5s infinite;
        pointer-events: none;
    }

    .image-placeholder {
        background: linear-gradient(90deg, #f0f0f0 25%, #e0e0e0 50%, #f0f0f0 75%);
        background-size: 200% 100%;
        animation: shimmer 1.5s infinite;
        border-radius: 8px;
        corner-shape: squircle;
    }

    @keyframes shimmer {
        0% {
            background-position: -200% 0;
        }
        100% {
            background-position: 200% 0;
        }
    }
</style>
