<script>
    import { fade } from "../../utils/motion.js";
    import X from "lucide-svelte/icons/x";
    import IncidentIcon from "../shared/IncidentIcon.svelte";
    import { activeMarkerId, mapPanTo } from "../../stores/appStore.js";
    import { t } from "../../utils/i18n.js";
    import LiveTimestamp from "../shared/LiveTimestamp.svelte";
    import { formatIncidentType, incidentArea, sourceColor } from "../../utils/incidentAppearance.js";

    export let incident;

    let isHovered = false;
    $: isClicked = $activeMarkerId === (incident.renderKey || incident.id) || $activeMarkerId === incident.id;
    let markerEl;
    let showBelow = false;

    // The card is one derived state instead of a condition repeated per use:
    //   hidden ──hover while nothing is pinned──▶ preview ──leave──▶ hidden
    //   any ──click──▶ pinned ──click / close / map click──▶ hidden
    // Hovering other markers never previews over a pinned card.
    /** @type {"hidden" | "preview" | "pinned"} */
    $: cardMode = isClicked ? "pinned" : isHovered && !$activeMarkerId ? "preview" : "hidden";

    function onEnter() {
        isHovered = true;

        if (markerEl) {
            // Estimate max height of hover card + buffer
            showBelow = markerEl.getBoundingClientRect().top < 320;
        }
    }

    function onLeave() {
        isHovered = false;
    }

    function toggleClick(e) {
        e.stopPropagation();
        if (isClicked) {
            $activeMarkerId = null;
            isHovered = false;
        } else {
            if (incident.latitude != null && incident.longitude != null) {
                mapPanTo.set({
                    id: incident.renderKey || incident.id,
                    latitude: incident.latitude,
                    longitude: incident.longitude,
                    preserveZoom: true,
                });
            }
            $activeMarkerId = incident.renderKey || incident.id;
        }
    }

    // Raise the MapLibre marker wrapper above the others while its card shows.
    $: if (markerEl) {
        const mlMarker = markerEl.closest(".maplibregl-marker");
        if (mlMarker) mlMarker.style.zIndex = cardMode === "hidden" ? "" : "9999";
    }

    $: severity = incident.severity >= 1 && incident.severity <= 5 ? incident.severity : null;
    $: area = incidentArea(incident);
    $: description = incident.description === t("fallback.descriptionUnavailable")
        ? ""
        : cleanDescription(incident.description);

    // Older records can carry a neighborhood suffix or a leaked model prompt.
    function cleanDescription(text) {
        return (text || "")
            .split("Neighborhood:")[0]
            .replace(
                /Provide a factual.*?Keep the summary under 200 characters\. Add related emojis\. Summarize this traffic incident in one fluent sentence\.\s*/i,
                "",
            )
            .trim();
    }
</script>

<!-- Hover previews supplement the keyboard-accessible marker button. -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
    class="marker-container"
    bind:this={markerEl}
    on:mouseenter={onEnter}
    on:mouseleave={onLeave}
>
    <button
        class="icon-wrapper"
        type="button"
        aria-label={`View ${formatIncidentType(incident.type) || "incident"} at ${incident.location}`}
        aria-expanded={isClicked}
        on:click={toggleClick}
        class:inactive={!incident.active}
        class:is-clicked={isClicked}
        style="--marker-color: {sourceColor(incident.source)}"
    >
        <IncidentIcon type={incident.type} size={15} />
    </button>

    {#if cardMode !== "hidden"}
        <!-- The map closes the open card on any click that reaches it. -->
        <!-- svelte-ignore a11y_click_events_have_key_events -->
        <div
            class="hover-card"
            class:show-below={showBelow}
            class:is-clicked={isClicked}
            transition:fade={{ duration: 140 }}
            on:click|stopPropagation
        >
            <div class="card-header">
                <div>
                    <strong>{formatIncidentType(incident.type) || t("fallback.incidentType")}</strong>
                    <LiveTimestamp timestamp={incident.timestamp} />
                </div>
                {#if isClicked}
                    <button
                        class="close-btn"
                        type="button"
                        aria-label="Close incident details"
                        on:click={() => {
                            $activeMarkerId = null;
                            isHovered = false;
                        }}><X size={16} strokeWidth={2.4} aria-hidden="true" /></button
                    >
                {/if}
            </div>
            {#if severity || !incident.active}
                <div class="card-status">
                    {#if severity}
                        <span style="color: var(--severity-{severity})">{t("severity.label", { level: t(`severity.${severity}`) })}</span>
                    {/if}
                    {#if !incident.active}<span>{t("status.inactive")}</span>{/if}
                </div>
            {/if}
            <dl>
                <dt>{t("table.location")}</dt>
                <dd>{incident.location}</dd>
                {#if area}
                    <dt>Area</dt>
                    <dd>{area}</dd>
                {/if}
            </dl>
            {#if description}<p>{description}</p>{/if}
            {#if incident.details?.length > 0}
                <ul>
                    {#each incident.details as detail}<li>{detail}</li>{/each}
                </ul>
            {/if}
        </div>
    {/if}
</div>

<style>
    .marker-container {
        position: relative;
        width: 44px;
        height: 44px;
        display: grid;
        place-items: center;
    }

    .icon-wrapper {
        position: relative;
        width: 30px;
        height: 30px;
        display: grid;
        place-items: center;
        padding: 0;
        border: 2px solid #fff;
        border-radius: 50%;
        background: var(--marker-color);
        color: #fff;
        box-shadow: 0 1px 4px rgba(0, 0, 0, 0.35);
        cursor: pointer;
        transition: transform 0.18s var(--ease-out);
    }

    .icon-wrapper::after { content: ""; position: absolute; inset: -9px; border-radius: 50%; }
    .icon-wrapper:hover,
    .icon-wrapper.is-clicked { transform: scale(1.18); }
    .icon-wrapper.inactive { background: #6c6c70; }

    .hover-card {
        position: absolute;
        bottom: 46px;
        left: 50%;
        z-index: 1;
        width: 280px;
        max-height: 300px;
        overflow-y: auto;
        overscroll-behavior: contain;
        padding: 14px;
        transform: translateX(-50%);
        border-radius: var(--radius-md);
        background: var(--bg-surface);
        color: var(--text-main);
        box-shadow: var(--shadow-md);
        font-size: 0.875rem;
        line-height: 1.4;
        pointer-events: none;
        cursor: auto;
    }

    .hover-card.is-clicked { pointer-events: auto; }
    .hover-card.show-below { bottom: auto; top: 46px; }

    .card-header { display: flex; justify-content: space-between; gap: 10px; }
    .card-header > div { min-width: 0; color: var(--text-muted); font-size: 0.8125rem; }
    strong { display: block; color: var(--text-main); font-size: 1rem; font-weight: 600; line-height: 1.3; }

    .card-status { display: flex; gap: 10px; margin-top: 6px; color: var(--text-muted); font-size: 0.8125rem; font-weight: 600; }

    dl { display: grid; grid-template-columns: auto 1fr; gap: 2px 10px; margin: 10px 0 0; }
    dt { color: var(--text-muted); }
    dd { margin: 0; overflow-wrap: anywhere; }
    p { margin: 10px 0 0; color: var(--text-dark); overflow-wrap: anywhere; }

    ul { list-style: none; margin: 10px 0 0; padding: 8px 0 0; border-top: 1px solid var(--border-color); color: var(--text-muted); font-size: 0.8125rem; }
    li { padding: 1px 0; overflow-wrap: anywhere; }

    .close-btn {
        position: relative;
        width: 28px;
        height: 28px;
        flex: none;
        display: grid;
        place-items: center;
        padding: 0;
        border: 0;
        border-radius: 50%;
        background: var(--fill);
        color: var(--text-muted);
        cursor: pointer;
    }

    .close-btn::after { content: ""; position: absolute; inset: -8px; }
    .close-btn:hover { color: var(--text-main); }
</style>
