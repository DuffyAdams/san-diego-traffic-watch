<script>
    import { slide } from "../../utils/motion.js";
    import X from "lucide-svelte/icons/x";
    import IncidentIcon from "../shared/IncidentIcon.svelte";
    import { activeMarkerId, mapPanTo } from "../../stores/appStore.js";
    import { t } from "../../utils/i18n.js";

    export let incident;

    let isHovered = false;
    $: isClicked = $activeMarkerId === (incident.renderKey || incident.id) || $activeMarkerId === incident.id;
    let markerEl;
    let showBelow = false;

    function onEnter() {
        isHovered = true;

        if (markerEl) {
            const rect = markerEl.getBoundingClientRect();
            // Estimate max height of hover card + buffer
            if (rect.top < 320) {
                showBelow = true;
            } else {
                showBelow = false;
            }
        }

        // Walk up to the MapLibre marker wrapper and raise it above all others
        const mlMarker = markerEl?.closest(".maplibregl-marker");
        if (mlMarker && !$activeMarkerId) mlMarker.style.zIndex = "9999";
    }

    function onLeave() {
        isHovered = false;
        const mlMarker = markerEl?.closest(".maplibregl-marker");
        if (mlMarker && !isClicked) mlMarker.style.zIndex = "";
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

    // Reactively update z-index when state changes
    $: {
        if (markerEl) {
            const mlMarker = markerEl.closest(".maplibregl-marker");
            if (mlMarker) {
                mlMarker.style.zIndex =
                    (isHovered && !$activeMarkerId) || isClicked ? "9999" : "";
            }
        }
    }

    // Color based on source and active status
    $: sourceColor =
        incident.source === "SDFD"
            ? "#ff3333"
            : incident.source === "SDPD"
              ? "#3366ff"
              : incident.source === "SDSO"
                ? "#00ccff"
                : "#ffaa33"; // Default for CHP/Traffic

    // Dim the color if inactive
    $: iconColor = incident.active ? sourceColor : "#666666";

    // 4-step brightness (opacity) based on event age
    $: ageMs = Date.now() - new Date(incident.timestamp).getTime();
    $: ageMinutes = ageMs / (1000 * 60);

    $: activeOpacity =
        ageMinutes < 30
            ? 1
            : ageMinutes < 60
              ? 0.8
              : ageMinutes < 120
                ? 0.75
                : 0.75;

    $: markerOpacity =
        (isHovered && !$activeMarkerId) || isClicked
            ? 1
            : incident.active
              ? activeOpacity
              : 0.65;

    const severityConfig = {
        1: { label: "Minor", color: "#64748b" },
        2: { label: "Low", color: "#06b6d4" },
        3: { label: "Moderate", color: "#eab308" },
        4: { label: "High", color: "#f97316" },
        5: { label: "Critical", color: "#ef4444" },
    };
    $: sevInfo = incident.severity ? severityConfig[incident.severity] : null;
</script>

<!-- Hover previews supplement the keyboard-accessible marker button. -->
<!-- svelte-ignore a11y_no_static_element_interactions -->
<div
    class="marker-container"
    bind:this={markerEl}
    on:mouseenter={onEnter}
    on:mouseleave={onLeave}
    style="opacity: {markerOpacity};"
>
    <!-- Pulsating Ring for Active Incidents (recent < 15min) -->
    {#if incident.active && ageMinutes <= 15}
        <div
            class="pulse-ring"
            style="background-color: {sourceColor}40;"
        ></div>
    {/if}

    <!-- Icon Container -->
    <button
        class="icon-wrapper"
        type="button"
        aria-label={`View ${incident.type || "incident"} at ${incident.location}`}
        aria-expanded={isClicked}
        on:click={toggleClick}
        class:inactive={!incident.active}
        class:is-clicked={isClicked}
        style="--icon-color: {iconColor}; --glow-color: {sourceColor};"
    >
        <IncidentIcon
            type={incident.type}
            size={14}
            fill="none"
            color={iconColor}
        />
    </button>

    <!-- Hover Preview Card -->
    {#if (isHovered && !$activeMarkerId) || isClicked}
        <div
            class="hover-card"
            class:show-below={showBelow}
            class:is-clicked={isClicked}
            transition:slide={{ duration: 200 }}
        >
            <div class="card-header">
                <span class="type"
                    >{incident.type || t("fallback.incidentType")}</span
                >
                <div style="display: flex; align-items: center; gap: 8px;">
                    {#if sevInfo}
                        <span
                            class="sev-pill"
                            style="--severity-color: {sevInfo.color};"
                            >{sevInfo.label}</span
                        >
                    {/if}
                    <span class="time">{incident.time}</span>
                    {#if isClicked}
                        <button
                            class="close-btn"
                            type="button"
                            aria-label="Close incident details"
                            on:click={(e) => {
                                e.stopPropagation();
                                $activeMarkerId = null;
                                isHovered = false;
                            }}><X size={16} aria-hidden="true" /></button
                        >
                    {/if}
                </div>
            </div>

            <div class="card-body">
                <div class="location">
                    <span class="label">Location</span>
                    <span class="value text-truncate">{incident.location}</span>
                </div>
                {#if incident.neighborhood && incident.neighborhood !== "N/A" && incident.neighborhood !== ""}
                    <div class="neighborhood">
                        <span class="label">Area</span>
                        <span class="value">{incident.neighborhood}</span>
                    </div>
                {/if}
                {#if incident.description && incident.description !== t("fallback.descriptionUnavailable")}
                    <div class="description">
                        <span class="label">Details</span>
                        <span class="value desc-text"
                            >{incident.description
                                .split("Neighborhood:")[0]
                                .replace(
                                    /Provide a factual.*?Keep the summary under 200 characters\. Add related emojis\. Summarize this traffic incident in one fluent sentence\.\s*/i,
                                    "",
                                )
                                .trim()}</span
                        >
                    </div>
                {/if}
                {#if incident.details && incident.details.length > 0}
                    <div class="details">
                        {#each incident.details as detail}
                            <div class="detail-line">{detail}</div>
                        {/each}
                    </div>
                {/if}
            </div>

        </div>
    {/if}
</div>

<style>
    .marker-container {
        position: relative;
        cursor: pointer;
        /* Expand the container itself to act as the native hit area */
        width: 48px;
        height: 48px;
        border-radius: 50%;
        background-color: rgba(
            0,
            0,
            0,
            0.01
        ); /* Barely painted so iOS registers touch */
        -webkit-tap-highlight-color: transparent;
        z-index: 10;
        display: flex;
        align-items: center;
        justify-content: center;
        transition: opacity 0.2s ease;
    }

    @media (pointer: coarse) {
        .marker-container {
            width: 64px; /* Huge reliable touch area on mobile */
            height: 64px;
        }
    }

    .marker-container:hover {
        z-index: 1000;
    }

    .marker-container:hover .pulse-ring {
        display: none;
    }

    .marker-container:hover .icon-wrapper,
    .icon-wrapper.is-clicked {
        box-shadow: 0 0 0 4px color-mix(in srgb, var(--icon-color) 20%, transparent), var(--shadow-sm);
        transform: scale(1.08);
    }

    .icon-wrapper {
        display: flex;
        align-items: center;
        justify-content: center;
        width: 26px;
        height: 26px;
        background-color: var(--bg-surface);
        border-radius: 50%;
        position: relative;
        z-index: 2;
        box-shadow: var(--shadow-sm);
        border: 2px solid var(--icon-color);
        transition: transform .2s var(--ease-out), box-shadow .2s;
        padding: 3px;
        cursor: pointer;
    }

    .icon-wrapper.inactive {
        width: 16px;
        height: 16px;
        box-shadow: none;
        border: 1px solid rgba(150, 150, 150, 0.4);
        opacity: 0.85;
        background-color: var(--bg-surface);
    }

    .marker-container:hover .icon-wrapper.inactive,
    .icon-wrapper.inactive.is-clicked {
        opacity: 1;
        box-shadow: var(--shadow-sm);
        transform: scale(1.2);
        border-color: #fff;
    }

    .pulse-ring {
        position: absolute;
        top: 50%;
        left: 50%;
        margin-top: -12px;
        margin-left: -12px;
        width: 24px;
        height: 24px;
        background-color: rgba(255, 51, 51, 0.4);
        border-radius: 50%;
        z-index: 1;
        animation: pulse 2s infinite cubic-bezier(0.4, 0, 0.2, 1);
        pointer-events: none;
    }

    @keyframes pulse {
        0% {
            transform: scale(0.5);
            opacity: 1;
        }
        100% {
            transform: scale(1.5);
            opacity: 0;
        }
    }

    /* Hover Card */
    .hover-card {
        position: absolute;
        bottom: 50%;
        margin-bottom: 12px; /* Position above the icon center */
        left: 50%;
        transform-origin: bottom center;
        transform: translateX(-50%);
        width: 280px;
        max-height: 300px;
        overflow-y: auto;
        background: var(--bg-surface);
        border: 1px solid var(--border-color);
        border-radius: 14px;
        corner-shape: squircle;
        padding: 14px;
        box-shadow: var(--shadow-md);
        pointer-events: none; /* Let mouse remain on dot */
        color: var(--text-main);
        font-family: var(--font-body);
        z-index: 9999;
    }

    .hover-card.is-clicked {
        pointer-events: auto;
    }

    .hover-card.show-below {
        bottom: auto;
        top: 24px; /* Position below the dot */
        transform-origin: top center;
    }

    .card-header {
        display: flex;
        justify-content: space-between;
        align-items: center;
        border-bottom: 1px solid var(--border-color);
        padding-bottom: 10px;
        margin-bottom: 10px;
        font-size: 0.75rem;
    }

    .type {
        color: var(--text-main);
        font-weight: bold;
        max-width: 140px;
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
    }

    .time {
        color: var(--text-muted);
        font-size: 0.7rem;
    }

    .card-body {
        display: flex;
        flex-direction: column;
        gap: 8px;
        font-size: 0.78rem;
    }

    .location {
        display: flex;
        gap: 6px;
    }

    .neighborhood {
        display: flex;
        gap: 6px;
    }

    .label {
        color: var(--text-muted);
        font-weight: bold;
        min-width: 58px;
    }

    .value {
        color: var(--text-main);
    }

    .text-truncate {
        white-space: nowrap;
        overflow: hidden;
        text-overflow: ellipsis;
        flex: 1;
    }

    .description {
        display: flex;
        gap: 6px;
        margin-top: 4px;
        padding-top: 4px;
        border-top: 1px solid var(--border-color);
    }

    .desc-text {
        white-space: normal;
        word-wrap: break-word;
        line-height: 1.3;
        color: var(--text-dark);
        flex: 1;
    }

    .details {
        margin-top: 4px;
        padding-top: 4px;
        border-top: 1px solid var(--border-color);
        font-size: 0.7rem;
    }

    .detail-line {
        color: var(--text-muted);
        padding: 1px 0;
        white-space: normal;
        word-wrap: break-word;
    }

    .close-btn {
        width: 34px;
        height: 34px;
        display: grid;
        place-items: center;
        padding: 0;
        border: 0;
        border-radius: 10px;
        color: var(--text-muted);
        background: var(--bg-surface-elevated);
        cursor: pointer;
        transition: background .2s, color .2s, transform .2s var(--ease-out);
    }

    .close-btn:hover { background: var(--hover-bg); color: var(--text-main); }
    .close-btn:active { transform: scale(.95); }

    .sev-pill {
        font-size: 0.65rem;
        font-weight: 700;
        color: var(--text-main);
        background: color-mix(in srgb, var(--severity-color) 12%, var(--bg-surface));
        border: 1px solid color-mix(in srgb, var(--severity-color) 40%, var(--border-color));
        border-radius: 7px;
        corner-shape: squircle;
        padding: 1px 4px;
        line-height: 1;
        text-align: center;
        min-width: 14px;
    }
</style>
