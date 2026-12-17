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
    </div>
{/if}

<style>
    .image-shell,
    .image-placeholder {
        width: 100%;
        height: 100%;
        overflow: hidden;
        background: var(--map-placeholder);
    }

    .lazy-image {
        display: block;
        width: 100%;
        height: 100%;
        object-fit: cover;
        opacity: 0;
        transition: opacity 240ms ease;
    }

    .lazy-image.loaded { opacity: 1; }
</style>
