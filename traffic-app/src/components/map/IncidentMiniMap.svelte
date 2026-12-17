<script context="module">
    import {
        loadMapLibraries as loadSharedMapLibraries,
        PMTILES_URL,
    } from "../../utils/mapRuntime.js";

    // Keep comfortably below common mobile WebGL context limits. The full map,
    // charts, and browser UI may all need GPU resources at the same time.
    const MAX_ACTIVE_MINI_MAPS = 4;
    let activeMiniMaps = [];
    let maplibregl = null;

    async function loadMapLibraries() {
        const libraries = await loadSharedMapLibraries();
        maplibregl = libraries.maplibregl;
        return libraries;
    }

    function claimMiniMapSlot(instance) {
        activeMiniMaps = activeMiniMaps.filter((item) => item !== instance);
        activeMiniMaps.push(instance);

        while (activeMiniMaps.length > MAX_ACTIVE_MINI_MAPS) {
            const evictionIndex = activeMiniMaps.findIndex(
                (item) => item !== instance && !item.isNearViewport(),
            );

            if (evictionIndex === -1) break;
            const [evicted] = activeMiniMaps.splice(evictionIndex, 1);
            evicted?.deactivate();
        }
    }

    function releaseMiniMapSlot(instance) {
        activeMiniMaps = activeMiniMaps.filter((item) => item !== instance);
    }
</script>

<script>
    import { onMount, onDestroy, tick } from "svelte";
    import IncidentIcon from "../shared/IncidentIcon.svelte";
    import { incidentColor } from "../../utils/incidentAppearance.js";
    import { pageVisible } from "../../stores/pageActivity.js";
    import { t } from "../../utils/i18n.js";
    import { shareableMap } from "../../utils/shareImage.js";
    import { themedMapStyle, applyMapTheme } from "../../utils/mapTheme.js";

    export let latitude = null;
    export let longitude = null;
    export let type = "Incident";
    export let deferActivation = false;
    export let darkMode = true;

    $: if (map) applyMapTheme(map, darkMode);

    const MINI_MAP_ZOOM = 13.6;
    const ACTIVATION_DELAY_MS = 250;
    const DEACTIVATION_DELAY_MS = 700;
    let shell;
    let mapContainer;
    let map;
    let observer;
    let resizeObserver;
    let resizeFrame = 0;
    let activationTimer = 0;
    let deactivationTimer = 0;
    let readyFallbackTimer = 0;
    let isNearViewport = false;
    // Lifecycle of the WebGL map behind this card (replaces the old
    // canRenderMap / mapReady / mapUnavailable booleans):
    //
    //   idle ──near viewport 250 ms, slot granted──▶ mounting ──first render──▶ ready
    //   mounting | ready ──offscreen or hidden 700 ms, or evicted──▶ idle
    //   mounting ──library or WebGL failure──▶ unavailable
    //   unavailable ──offscreen or hidden 700 ms──▶ idle   (retried on return)
    //
    // `unavailable` used to be permanent. The usual cause is WebGL (context
    // limits on mobile, a lost context), which a later attempt can survive.
    /** @type {"idle" | "mounting" | "ready" | "unavailable"} */
    let phase = "idle";
    let hasRenderedOnce = false;
    let isDestroyed = false;
    let initRequestId = 0;
    let lastCoordinateKey = "";

    const miniMapInstance = {
        deactivate() {
            cancelMapDeactivation();
            phase = "idle";
            initRequestId++;
            destroyMap(false);
        },
        isNearViewport() {
            return isNearViewport;
        },
        isMapReady() {
            return phase === "ready";
        },
    };

    function hasMapSlot(state = phase) {
        return state === "mounting" || state === "ready";
    }

    function canActivateMap() {
        return $pageVisible && isNearViewport && (!deferActivation || hasRenderedOnce);
    }

    function requestMapSlot() {
        if (!canActivateMap()) return;
        cancelMapDeactivation();
        claimMiniMapSlot(miniMapInstance);
        if (!hasMapSlot()) phase = "mounting";
    }

    function scheduleMapActivation() {
        if (!canActivateMap() || phase !== "idle" || activationTimer) return;

        activationTimer = window.setTimeout(() => {
            activationTimer = 0;
            requestMapSlot();
        }, ACTIVATION_DELAY_MS);
    }

    function cancelMapActivation() {
        if (!activationTimer) return;
        window.clearTimeout(activationTimer);
        activationTimer = 0;
    }

    function cancelMapDeactivation() {
        if (!deactivationTimer) return;
        window.clearTimeout(deactivationTimer);
        deactivationTimer = 0;
    }

    function scheduleMapDeactivation() {
        cancelMapActivation();
        if (deactivationTimer) return;

        deactivationTimer = window.setTimeout(() => {
            deactivationTimer = 0;
            if (isDestroyed || (isNearViewport && $pageVisible)) return;
            // An unavailable map also returns to idle: the next entry retries it.
            phase = "idle";
            initRequestId++;
            destroyMap();
        }, DEACTIVATION_DELAY_MS);
    }

    function clearReadyFallbackTimer() {
        if (!readyFallbackTimer) return;
        window.clearTimeout(readyFallbackTimer);
        readyFallbackTimer = 0;
    }

    function markMapReady() {
        if (!map || isDestroyed || phase !== "mounting") return;
        clearReadyFallbackTimer();
        phase = "ready";
        hasRenderedOnce = true;
    }

    function scheduleReadyFallback(delay = 700) {
        if (readyFallbackTimer || phase !== "mounting" || !map || isDestroyed) return;

        readyFallbackTimer = window.setTimeout(() => {
            readyFallbackTimer = 0;
            markMapReady();
        }, delay);
    }

    function startResizeObserver() {
        if (resizeObserver || !("ResizeObserver" in window) || !shell) return;

        resizeObserver = new ResizeObserver(() => {
            if (!map || resizeFrame) return;
            resizeFrame = requestAnimationFrame(() => {
                resizeFrame = 0;
                if (!map) return;
                map.resize();
            });
        });

        resizeObserver.observe(shell);
        if (mapContainer) {
            resizeObserver.observe(mapContainer);
        }
    }

    function stopResizeObserver() {
        if (!resizeObserver) return;
        resizeObserver.disconnect();
        resizeObserver = null;
        if (resizeFrame) {
            cancelAnimationFrame(resizeFrame);
            resizeFrame = 0;
        }
    }

    async function createMap() {
        const requestId = ++initRequestId;
        if (
            map ||
            phase !== "mounting" ||
            longitude == null ||
            latitude == null ||
            !mapContainer
        )
            return;

        try {
            await loadMapLibraries();
            await tick();
        } catch (error) {
            console.warn("IncidentMiniMap: failed to load map libraries", error);
            handleMapUnavailable();
            return;
        }

        if (
            isDestroyed ||
            requestId !== initRequestId ||
            map ||
            phase !== "mounting" ||
            longitude == null ||
            latitude == null ||
            !mapContainer ||
            !document.body.contains(mapContainer)
        ) {
            return;
        }

        try {
            map = new maplibregl.Map({
                container: mapContainer,
                style: themedMapStyle(getStyle(), darkMode),
                center: [longitude, latitude],
                zoom: MINI_MAP_ZOOM,
                interactive: false,
                attributionControl: false,
                fadeDuration: 0,
                pixelRatio: Math.min(window.devicePixelRatio || 1, 1.25),
                maxTileCacheSize: 12,
                maxTileCacheZoomLevels: 1,
            });
        } catch (error) {
            console.warn("IncidentMiniMap: failed to create map", error);
            handleMapUnavailable();
            return;
        }

        startResizeObserver();

        map.on("error", (event) => {
            console.warn("IncidentMiniMap: map failed to load", event?.error || event);
            scheduleReadyFallback();
        });

        map.once("load", () => {
            applyMapTheme(map, darkMode);
            updatePosition();
            requestAnimationFrame(() => {
                if (map) {
                    map.resize();
                    scheduleReadyFallback();
                }
            });
        });

        map.once("idle", () => {
            validateRenderedMap();
        });
    }

    function destroyMap(releaseSlot = true) {
        if (releaseSlot) {
            releaseMiniMapSlot(miniMapInstance);
        }
        stopResizeObserver();
        if (!map) return;
        clearReadyFallbackTimer();
        map.remove();
        map = null;
    }

    function handleMapUnavailable() {
        phase = "unavailable";
        initRequestId++;
        destroyMap();
    }

    function validateRenderedMap() {
        if (!map || isDestroyed) return;

        const renderedFeatures = map.queryRenderedFeatures({
            layers: [
                "earth",
                "landuse_park",
                "water",
                "buildings",
                "road_minor",
                "road_major",
                "road_highway_casing",
                "road_highway",
            ],
        });

        if (renderedFeatures.length === 0) {
            scheduleReadyFallback(250);
            return;
        }

        markMapReady();
    }

    function getStyle() {
        return {
            version: 8,
            name: "Incident Mini Map",
            light: {
                anchor: "viewport",
                color: "#d7e3ff",
                intensity: 0.28,
                position: [1.2, 210, 35],
            },
            sources: {
                sandiego: {
                    type: "vector",
                    url: "pmtiles://" + PMTILES_URL,
                },
            },
            glyphs: "/fonts/{fontstack}/{range}.pbf",
            layers: [
                {
                    id: "background",
                    type: "background",
                    paint: { "background-color": "#08090a" },
                },
                {
                    id: "earth",
                    source: "sandiego",
                    "source-layer": "earth",
                    type: "fill",
                    paint: { "fill-color": "#101317" },
                },
                {
                    id: "landuse_park",
                    source: "sandiego",
                    "source-layer": "landuse",
                    filter: [
                        "in",
                        "kind",
                        "park",
                        "nature_reserve",
                        "garden",
                        "golf_course",
                    ],
                    type: "fill",
                    paint: { "fill-color": "#0a1a0e", "fill-opacity": 0.65 },
                },
                {
                    id: "water",
                    source: "sandiego",
                    "source-layer": "water",
                    type: "fill",
                    paint: { "fill-color": "#06111d" },
                },
                {
                    id: "buildings",
                    source: "sandiego",
                    "source-layer": "buildings",
                    type: "fill-extrusion",
                    minzoom: 13,
                    paint: {
                        "fill-extrusion-color": "#202632",
                        "fill-extrusion-height": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            13,
                            0,
                            15,
                            ["case", ["has", "height"], ["get", "height"], 10],
                        ],
                        "fill-extrusion-base": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            13,
                            0,
                            15,
                            [
                                "case",
                                ["has", "min_height"],
                                ["get", "min_height"],
                                0,
                            ],
                        ],
                        "fill-extrusion-opacity": 0.62,
                        "fill-extrusion-vertical-gradient": true,
                    },
                },
                {
                    id: "road_minor",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["in", "kind", "minor_road", "other"],
                    type: "line",
                    minzoom: 12,
                    paint: {
                        "line-color": "#262c36",
                        "line-width": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            12,
                            0.5,
                            16,
                            2,
                        ],
                    },
                },
                {
                    id: "road_major",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["in", "kind", "major_road", "medium_road"],
                    type: "line",
                    paint: {
                        "line-color": "#3d465c",
                        "line-width": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            10,
                            1,
                            16,
                            4,
                        ],
                    },
                },
                {
                    id: "road_highway_casing",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["==", "kind", "highway"],
                    type: "line",
                    paint: {
                        "line-color": "#112f78",
                        "line-width": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            8,
                            2,
                            16,
                            8,
                        ],
                        "line-opacity": 0.45,
                    },
                },
                {
                    id: "road_highway",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["==", "kind", "highway"],
                    type: "line",
                    paint: {
                        "line-color": "#2f66ff",
                        "line-width": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            8,
                            1,
                            16,
                            5,
                        ],
                        "line-opacity": 0.9,
                    },
                },
                {
                    id: "road_label_named",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: [
                        "all",
                        ["has", "name"],
                        ["in", "kind", "highway", "major_road", "medium_road", "minor_road"],
                    ],
                    type: "symbol",
                    minzoom: 13,
                    layout: {
                        "text-field": "{name}",
                        "text-font": ["Noto Sans Regular"],
                        "text-size": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            13,
                            9,
                            16,
                            11,
                        ],
                        "symbol-placement": "line",
                        "symbol-spacing": 240,
                        "text-max-angle": 30,
                        "text-allow-overlap": false,
                        "text-ignore-placement": false,
                    },
                    paint: {
                        "text-color": "#aab4c7",
                        "text-halo-color": "#08090a",
                        "text-halo-width": 1.25,
                        "text-opacity": 0.86,
                    },
                },
            ],
        };
    }

    function updatePosition() {
        if (!map || longitude == null || latitude == null) return;
        const center = [longitude, latitude];
        map.jumpTo({ center });
    }

    function resetForCoordinateChange(latitude, longitude) {
        const coordinateKey = `${latitude ?? ""},${longitude ?? ""}`;
        if (coordinateKey === lastCoordinateKey) return;

        lastCoordinateKey = coordinateKey;
        // Keep the slot and rebuild at the new position; give a failed map a new try.
        if (hasMapSlot()) phase = "mounting";
        else if (phase === "unavailable") phase = "idle";
        initRequestId++;
        destroyMap(false);
    }

    onMount(() => {
        isDestroyed = false;
        if (longitude == null || latitude == null) return;

        if (!("IntersectionObserver" in window)) {
            isNearViewport = true;
            requestMapSlot();
            return;
        }

        observer = new IntersectionObserver(
            ([entry]) => {
                isNearViewport = entry.isIntersecting;
                if (isNearViewport) {
                    cancelMapDeactivation();
                    scheduleMapActivation();
                } else {
                    scheduleMapDeactivation();
                }
            },
            {
                rootMargin: "180px 0px",
                threshold: 0,
            },
        );
        observer.observe(shell);
    });

    $: resetForCoordinateChange(latitude, longitude);
    $: if ($pageVisible && isNearViewport && (!deferActivation || hasRenderedOnce) && phase === "idle")
        scheduleMapActivation();
    $: if (!$pageVisible) scheduleMapDeactivation();
    $: if (isNearViewport && phase === "mounting" && mapContainer && latitude != null && longitude != null) void createMap();
    $: updatePosition();

    onDestroy(() => {
        isDestroyed = true;
        initRequestId++;
        cancelMapActivation();
        cancelMapDeactivation();
        if (observer) observer.disconnect();
        destroyMap();
    });
</script>

<div
    class="mini-map-shell"
    class:pending={phase !== "ready"}
    bind:this={shell}
    use:shareableMap={() => phase === "ready" ? map : null}
    style="--marker-color: {incidentColor(type)};"
>
    {#if hasMapSlot(phase)}
        <div
            class:ready={phase === "ready"}
            class="mini-map"
            bind:this={mapContainer}
        ></div>
    {/if}
    <div class="mini-incident-icon" aria-hidden="true">
        <IncidentIcon {type} size={15} />
    </div>
    {#if phase !== "ready"}
        <div class="mini-map-status" class:visually-hidden={phase !== "unavailable"} role="status">
            <span>{t(phase === "unavailable" ? "state.mapUnavailable" : "state.loadingMap")}</span>
        </div>
    {/if}
</div>

<style>
    .mini-map-shell {
        position: relative;
        width: 100%;
        height: 100%;
        overflow: hidden;
        background: var(--map-placeholder);
    }

    .mini-map {
        position: absolute;
        inset: 0;
        opacity: 0;
        transition: opacity 280ms ease;
    }

    .mini-map.ready { opacity: 1; }

    .mini-map-status {
        position: absolute;
        inset: 0;
        display: grid;
        place-items: center;
        color: var(--text-muted);
        font-size: 0.8125rem;
    }

    .mini-incident-icon {
        position: absolute;
        left: 50%;
        top: 50%;
        z-index: 2;
        width: 30px;
        height: 30px;
        display: grid;
        place-items: center;
        transform: translate(-50%, -50%);
        border: 2px solid #fff;
        border-radius: 50%;
        background: var(--marker-color);
        color: #fff;
        box-shadow: 0 1px 4px rgba(0, 0, 0, 0.3);
        transition: opacity 200ms ease;
    }

    .pending .mini-incident-icon { opacity: 0; }
</style>
