<script>
    import { onMount, mount, tick, unmount } from "svelte";

    import { commuteHeaders } from "../../utils/commute.js";
    import IncidentMarker from "./IncidentMarker.svelte";
    import Route from "lucide-svelte/icons/route";
    import { loadMapLibraries, PMTILES_URL } from "../../utils/mapRuntime.js";
    import { formatTimeOnly, formatTimestamp } from "../../utils/helpers.js";
    import { formatIncidentType, incidentArea, sourceColor } from "../../utils/incidentAppearance.js";
    import { activeMarkerId, mapPanTo } from "../../stores/appStore.js";
    import { t, timestampValue } from "../../utils/i18n.js";
    import { fade, motionDuration } from "../../utils/motion.js";
    import { pageVisible } from "../../stores/pageActivity.js";
    import { themedMapStyle, applyMapTheme } from "../../utils/mapTheme.js";

    // We no longer rely on the parent's paginated feed.
    // MapTab fetches its own complete dataset.
    export let isVisible = false;
    export let darkMode = true;
    /** @type {import("../../utils/commute.js").Commute[]} */
    export let commutes = [];
    /** @type {(commute: import("../../utils/commute.js").Commute) => void} */
    export let onToggleCommute = () => {};

    $: if (map) applyMapTheme(map, darkMode);

    // ── Commutes ────────────────────────────────────────────────────────
    // While any are on, the map draws their routes and lists only what is on them.
    $: routes = commutes.filter((commute) => commute.on);
    // Names the same routes the same way, so editing one that is off changes nothing here.
    $: routeHeaders = commuteHeaders(routes);
    $: routesKey = routeHeaders["X-Commute"] ?? "";
    $: if (map && mapStatus === "ready") drawRoutes(routes, darkMode);
    $: if (map && mapStatus === "ready" && isVisible) frameRoutes(routesKey);
    $: refetchFor(routesKey);

    let framedRoutes = "";
    let listedRoutes = "";

    /** One commute needs no name; several go by where they lead, if that tells them apart. */
    function commuteLabel(commute, all) {
        if (all.length === 1) return t("commute.title", { count: 1 });
        const { from, to } = commute;
        return all.filter((other) => other.to.name === to.name).length === 1
            ? t("commute.mapTo", { to: to.name })
            : `${from.name} → ${to.name}`;
    }

    function drawRoutes(shown, dark) {
        const data = { type: "Feature", properties: {}, geometry: { type: "MultiLineString", coordinates: shown.map((route) => route.line) } };
        const source = map.getSource("commute");
        if (source) {
            source.setData(data);
        } else {
            map.addSource("commute", { type: "geojson", data });
            const shape = { type: "line", source: "commute", layout: { "line-cap": "round", "line-join": "round" } };
            const width = (low, high) => ["interpolate", ["linear"], ["zoom"], 9, low, 15, high];
            map.addLayer({ ...shape, id: "commute_casing", paint: { "line-width": width(7, 14) } }, "road_label_highway");
            map.addLayer({ ...shape, id: "commute_line", paint: { "line-width": width(4, 9) } }, "road_label_highway");
        }
        map.setPaintProperty("commute_casing", "line-color", dark ? "#0b2a4d" : "#ffffff");
        map.setPaintProperty("commute_line", "line-color", dark ? "#409cff" : "#0a6fe0");
    }

    /** Bring newly shown routes into view, unless an incident was asked for. */
    function frameRoutes(key) {
        if (key === framedRoutes) return;
        framedRoutes = key;
        const points = routes.flatMap((route) => route.line);
        if (points.length === 0 || $activeMarkerId) return;
        const bounds = points.reduce((box, point) => box.extend(point), new maplibregl.LngLatBounds(points[0], points[0]));
        map.resize();
        map.fitBounds(bounds, { padding: { top: 108, bottom: 48, left: 48, right: 64 }, maxZoom: 14, duration: motionDuration(600) });
    }

    function refetchFor(key) {
        if (key === listedRoutes) return;
        listedRoutes = key;
        incidentsController?.abort();
        incidentsController = undefined;
        allIncidents = [];
        fetchAllIncidents();
    }
    let allIncidents = [];
    let activeIncidents = [];
    // "Show on map" also works for incidents the map does not list (cleared, or
    // past the fetch limit). That one gets its own marker until it is dismissed.
    let focusedIncident = null;

    let mapContainer;
    let map;
    let markers = {}; // Store marker references by ID
    let refreshInterval;
    let incidentsController;
    let maplibregl = null;
    let isDestroyed = false;
    let resizeObserver;
    let resizeFrame = 0;

    // loading ──style loaded──▶ ready
    //    ├──WebGL or style failure──▶ failed ──Try again──▶ loading
    //    └──map library download failed──▶ needs-reload
    // The old mapReady + mapLoadError pair said "try again" without offering
    // a way to. A failed module fetch is cached by the browser until reload,
    // so that case offers a reload instead of a retry that cannot succeed.
    /** @type {"loading" | "ready" | "failed" | "needs-reload"} */
    let mapStatus = "loading";
    let mapError = "";
    /** Replaced in onMount; restarts initialization after a failure. */
    let retryMap = () => {};

    // One switch per filter button. Police and Sheriff share a switch, so the
    // two can no longer disagree (which the old pair of booleans allowed).
    const SOURCE_LAYER = { CHP: "traffic", SDPD: "police", SDSO: "police", SDFD: "fire" };
    let enabledLayers = { traffic: true, police: true, fire: true };
    /** @type {{ layer: "traffic" | "police" | "fire", label: string, sources: string[] }[]} */
    const LAYER_FILTERS = [
        { layer: "traffic", label: "Traffic", sources: ["CHP"] },
        { layer: "police", label: "Police and sheriff", sources: ["SDPD", "SDSO"] },
        { layer: "fire", label: "Fire", sources: ["SDFD"] },
    ];

    const SAN_DIEGO_BOUNDS = [
        [-117.35, 32.45], // Southwest corner
        [-116.75, 33.18], // Northeast corner
    ];
    const CONSTRAINT_PADDING = {
        lng: 0.06,
        lat: 0.04,
    };
    const CONSTRAINED_BOUNDS = [
        [
            SAN_DIEGO_BOUNDS[0][0] - CONSTRAINT_PADDING.lng,
            SAN_DIEGO_BOUNDS[0][1] - CONSTRAINT_PADDING.lat,
        ],
        [
            SAN_DIEGO_BOUNDS[1][0] + CONSTRAINT_PADDING.lng,
            SAN_DIEGO_BOUNDS[1][1] + CONSTRAINT_PADDING.lat,
        ],
    ];
    const [BOUNDS_SW, BOUNDS_NE] = CONSTRAINED_BOUNDS;
    const RUBBER_BAND_RESISTANCE = 0.18;
    const MIN_ZOOM = 9.2;
    const INCIDENT_FOCUS_MIN_ZOOM = 12.5;
    const INCIDENT_FOCUS_ZOOM = 14;

    function getIncidentRenderKey(incident) {
        return [
            incident.incident_no ?? incident.id ?? "",
            incident.timestamp ?? "",
            incident.location ?? "",
            incident.source ?? "",
        ].join("|");
    }

    function getMarkerDataKey(incident) {
        return JSON.stringify([
            incident.latitude,
            incident.longitude,
            incident.description,
            incident.location,
            incident.neighborhood,
            incident.type,
            incident.source,
            incident.severity,
            incident.active,
            incident.details,
        ]);
    }

    function clamp(value, min, max) {
        return Math.min(max, Math.max(min, value));
    }

    function getClampedCenter(center) {
        return new maplibregl.LngLat(
            clamp(center.lng, BOUNDS_SW[0], BOUNDS_NE[0]),
            clamp(center.lat, BOUNDS_SW[1], BOUNDS_NE[1]),
        );
    }

    function getRubberBandCenter(center) {
        let lng = center.lng;
        let lat = center.lat;
        let isOutside = false;

        if (lng < BOUNDS_SW[0]) {
            lng = BOUNDS_SW[0] + (lng - BOUNDS_SW[0]) * RUBBER_BAND_RESISTANCE;
            isOutside = true;
        } else if (lng > BOUNDS_NE[0]) {
            lng = BOUNDS_NE[0] + (lng - BOUNDS_NE[0]) * RUBBER_BAND_RESISTANCE;
            isOutside = true;
        }

        if (lat < BOUNDS_SW[1]) {
            lat = BOUNDS_SW[1] + (lat - BOUNDS_SW[1]) * RUBBER_BAND_RESISTANCE;
            isOutside = true;
        } else if (lat > BOUNDS_NE[1]) {
            lat = BOUNDS_NE[1] + (lat - BOUNDS_NE[1]) * RUBBER_BAND_RESISTANCE;
            isOutside = true;
        }

        return {
            center: new maplibregl.LngLat(lng, lat),
            isOutside,
        };
    }

    function softConstrain(lngLat, zoom) {
        const { center } = getRubberBandCenter(lngLat);
        return { center, zoom: Math.max(zoom, MIN_ZOOM) };
    }

    function getIncidentFocusZoom(preserveZoom = false) {
        if (!map) return INCIDENT_FOCUS_ZOOM;

        return preserveZoom
            ? Math.max(map.getZoom(), INCIDENT_FOCUS_MIN_ZOOM)
            : INCIDENT_FOCUS_ZOOM;
    }

    function snapBackToBounds(animated = true) {
        if (!map) return;

        const center = map.getCenter();
        const clamped = getClampedCenter(center);
        const needsSnap =
            center.lng !== clamped.lng || center.lat !== clamped.lat;

        if (!needsSnap) return;

        map.easeTo({
            center: clamped,
            duration: motionDuration(animated ? 260 : 0),
        });
    }

    /** @param {"traffic" | "police" | "fire"} layer */
    function toggleLayer(layer) {
        enabledLayers = { ...enabledLayers, [layer]: !enabledLayers[layer] };
    }

    async function fetchAllIncidents() {
        if (incidentsController || isDestroyed || !isVisible || document.hidden || !navigator.onLine) return;
        const controller = new AbortController();
        incidentsController = controller;
        try {
            const res = await fetch("/api/incidents?limit=150&active_only=true", {
                signal: controller.signal,
                headers: routeHeaders,
            });
            if (!res.ok) return;
            const data = await res.json();
            if (controller.signal.aborted || isDestroyed || !Array.isArray(data)) return;
            allIncidents = data
                .filter((inc) => inc && inc.incident_no && inc.timestamp)
                .map((inc) => ({
                    id: inc.incident_no,
                    renderKey: getIncidentRenderKey(inc),
                    timestamp: inc.timestamp,
                    time: formatTimestamp(inc.timestamp),
                    description: inc.description || t("fallback.descriptionUnavailable"),
                    location: inc.location || t("fallback.unknownLocation"),
                    neighborhood: inc.neighborhood || "",
                    latitude: inc.latitude ?? null,
                    longitude: inc.longitude ?? null,
                    type: inc.type || t("fallback.incidentType"),
                    active: Boolean(inc.active),
                    source: inc.source || "",
                    details: Array.isArray(inc.Details) ? inc.Details : [],
                    severity: inc.severity ?? null,
                }));
        } catch (err) {
            if (!controller.signal.aborted) console.error("MapTab: Error fetching incidents:", err);
        } finally {
            if (incidentsController === controller) incidentsController = undefined;
        }
    }

    function startPolling() {
        if (!map || refreshInterval || !isVisible || document.hidden) return;
        fetchAllIncidents();
        refreshInterval = setInterval(fetchAllIncidents, 60000);
    }

    function stopPolling() {
        incidentsController?.abort();
        incidentsController = undefined;
        clearInterval(refreshInterval);
        refreshInterval = undefined;
    }

    function scheduleMapResize() {
        if (!map || resizeFrame) return;

        void tick().then(() => {
            if (!map || resizeFrame || isDestroyed) return;
            resizeFrame = requestAnimationFrame(() => {
                resizeFrame = 0;
                if (!map || !mapContainer) return;
                const bounds = mapContainer.getBoundingClientRect();
                if (bounds.width === 0 || bounds.height === 0) return;
                map.resize();
                map.triggerRepaint();
            });
        });
    }

    function startResizeObserver() {
        if (resizeObserver || !("ResizeObserver" in window) || !mapContainer) return;
        resizeObserver = new ResizeObserver(scheduleMapResize);
        resizeObserver.observe(mapContainer);
    }

    function stopResizeObserver() {
        resizeObserver?.disconnect();
        resizeObserver = undefined;
        if (resizeFrame) {
            cancelAnimationFrame(resizeFrame);
            resizeFrame = 0;
        }
    }

    $: if (isVisible && $pageVisible && map) {
        startPolling();
        scheduleMapResize();
    } else {
        stopPolling();
    }

    $: {
        // Show all active incidents, filtered by source
        activeIncidents = allIncidents
            .filter((inc) => {
                if (inc.latitude == null || inc.longitude == null) return false;
                const layer = SOURCE_LAYER[inc.source];
                if (layer && !enabledLayers[layer]) return false;

                return inc.active;
            })
            .sort((a, b) => timestampValue(b.timestamp) - timestampValue(a.timestamp));

        // Call updateMarkers whenever activeIncidents changes
        if (map) {
            const listed = !focusedIncident || activeIncidents.some((inc) => inc.id === focusedIncident.id);
            updateMarkers(listed ? activeIncidents : [...activeIncidents, focusedIncident]);
        }
    }

    $: if (!$activeMarkerId) focusedIncident = null;

    // Reactively fly to a specific incident when mapPanTo is set
    $: if (map && $mapPanTo) {
        const panData = $mapPanTo;
        $mapPanTo = null; // Reset early
        $activeMarkerId = panData.id;
        if (panData.incident) {
            focusedIncident = { ...panData.incident, renderKey: `focused|${panData.incident.compositeId}` };
        }
        // The container might just have been unhidden, so wait a tick, resize, then fly
        setTimeout(() => {
            if (map) {
                map.resize();
                const targetZoom = getIncidentFocusZoom(
                    panData.preserveZoom,
                );
                map.flyTo({
                    center: [panData.longitude, panData.latitude],
                    zoom: targetZoom,
                    duration: motionDuration(1200),
                });
            }
        }, 150);
    }

    onMount(() => {
        isDestroyed = false;

        async function initializeMap() {
            mapStatus = "loading";
            mapError = "";
            let libraries;
            try {
                libraries = await loadMapLibraries();
            } catch (error) {
                console.error("MapTab: map libraries failed to load", error);
                if (isDestroyed) return;
                mapStatus = "needs-reload";
                mapError = "The map could not start. Check your connection and reload the page.";
                return;
            }
            maplibregl = libraries.maplibregl;
            if (isDestroyed || map || !mapContainer) return;

        // Local vector tiles use a palette matched to the selected app theme.
        /** @type {import('maplibre-gl').StyleSpecification} */
            const style = {
            version: 8,
            name: "San Diego Watch",
            light: {
                anchor: "viewport",
                color: "#d7e3ff",
                intensity: 0.35,
                position: [1.2, 210, 35],
            },
            sources: {
                sandiego: {
                    type: "vector",
                    url: "pmtiles://" + PMTILES_URL,
                },
            },
            // Local self-hosted glyphs (Noto Sans PBF fonts)
            glyphs: "/fonts/{fontstack}/{range}.pbf",
            layers: [
                // ── Background ──
                {
                    id: "background",
                    type: "background",
                    paint: {
                        "background-color": "rgba(8, 9, 10, 0)",
                    },
                },
                // ── Earth / Land ──
                {
                    id: "earth",
                    source: "sandiego",
                    "source-layer": "earth",
                    type: "fill",
                    paint: {
                        "fill-color": "#0f1114",
                    },
                },
                // ── Landcover (forests, grass at low zoom) ──
                {
                    id: "landcover",
                    source: "sandiego",
                    "source-layer": "landcover",
                    type: "fill",
                    paint: {
                        "fill-color": "#0d120e",
                        "fill-opacity": 0.5,
                    },
                },
                // ── Landuse (parks, industrial, etc.) ──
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
                        "recreation_ground",
                        "cemetery",
                        "forest",
                        "wood",
                    ],
                    type: "fill",
                    paint: {
                        "fill-color": "#0a1a0e",
                        "fill-opacity": 0.6,
                    },
                },
                {
                    id: "landuse_industrial",
                    source: "sandiego",
                    "source-layer": "landuse",
                    filter: [
                        "in",
                        "kind",
                        "industrial",
                        "railway",
                        "commercial",
                    ],
                    type: "fill",
                    paint: {
                        "fill-color": "#12100e",
                        "fill-opacity": 0.4,
                    },
                },
                {
                    id: "landuse_school",
                    source: "sandiego",
                    "source-layer": "landuse",
                    filter: [
                        "in",
                        "kind",
                        "school",
                        "university",
                        "college",
                        "hospital",
                    ],
                    type: "fill",
                    paint: {
                        "fill-color": "#110e14",
                        "fill-opacity": 0.4,
                    },
                },
                // ── Water ──
                {
                    id: "water",
                    source: "sandiego",
                    "source-layer": "water",
                    type: "fill",
                    paint: {
                        "fill-color": "#060d14",
                    },
                },
                // ── Boundaries ──
                {
                    id: "boundaries",
                    source: "sandiego",
                    "source-layer": "boundaries",
                    type: "line",
                    paint: {
                        "line-color": "#1a3a2a",
                        "line-width": 1,
                        "line-dasharray": [4, 3],
                        "line-opacity": 0.6,
                    },
                },
                // ── Buildings ──
                {
                    id: "buildings",
                    source: "sandiego",
                    "source-layer": "buildings",
                    type: "fill-extrusion",
                    minzoom: 13,
                    paint: {
                        "fill-extrusion-color": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            13,
                            "#141922",
                            16,
                            "#252d39",
                        ],
                        "fill-extrusion-height": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            13,
                            0,
                            15,
                            ["case", ["has", "height"], ["get", "height"], 12],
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
                        "fill-extrusion-opacity": 0.74,
                        "fill-extrusion-vertical-gradient": true,
                    },
                },
                // ── Roads (bottom to top: minor → major → highway) ──
                {
                    id: "road_other",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["==", "kind", "other"],
                    type: "line",
                    minzoom: 14,
                    paint: {
                        "line-color": "#1a1d22",
                        "line-width": 0.5,
                    },
                },
                {
                    id: "road_minor",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["==", "kind", "minor_road"],
                    type: "line",
                    minzoom: 12,
                    paint: {
                        "line-color": "#222730",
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
                    id: "road_medium",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["==", "kind", "medium_road"],
                    type: "line",
                    paint: {
                        "line-color": "#2a3040",
                        "line-width": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            8,
                            0.5,
                            14,
                            3,
                        ],
                    },
                },
                {
                    id: "road_major",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["==", "kind", "major_road"],
                    type: "line",
                    paint: {
                        "line-color": "#353e52",
                        "line-width": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            6,
                            0.5,
                            12,
                            2,
                            16,
                            4,
                        ],
                    },
                },
                // Highway casing (outline glow)
                {
                    id: "road_highway_casing",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["==", "kind", "highway"],
                    type: "line",
                    paint: {
                        "line-color": "#1a3366",
                        "line-width": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            6,
                            2,
                            12,
                            5,
                            16,
                            8,
                        ],
                        "line-opacity": 0.4,
                    },
                },
                // Highway fill
                {
                    id: "road_highway",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["==", "kind", "highway"],
                    type: "line",
                    paint: {
                        "line-color": "#2a55cc",
                        "line-width": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            6,
                            1,
                            12,
                            2.5,
                            16,
                            5,
                        ],
                        "line-opacity": 0.85,
                    },
                },
                // ── Road Labels ──
                {
                    id: "road_label_highway",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: ["all", ["==", "kind", "highway"], ["has", "ref"]],
                    type: "symbol",
                    minzoom: 7,
                    layout: {
                        "text-field": "{ref}",
                        "text-font": ["Noto Sans Medium"],
                        "text-size": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            7,
                            8,
                            10,
                            10,
                            14,
                            12,
                        ],
                        "symbol-placement": "line",
                        "symbol-spacing": 400,
                        "text-rotation-alignment": "map",
                        "text-max-angle": 30,
                    },
                    paint: {
                        "text-color": "#7799ee",
                        "text-halo-color": "#0a0e16",
                        "text-halo-width": 2,
                    },
                },
                {
                    id: "road_label_major",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: [
                        "all",
                        ["in", "kind", "major_road", "medium_road"],
                        ["has", "name"],
                    ],
                    type: "symbol",
                    minzoom: 11,
                    layout: {
                        "text-field": "{name}",
                        "text-font": ["Noto Sans Regular"],
                        "text-size": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            11,
                            8,
                            14,
                            11,
                            16,
                            13,
                        ],
                        "symbol-placement": "line",
                        "symbol-spacing": 300,
                        "text-rotation-alignment": "map",
                        "text-max-angle": 25,
                    },
                    paint: {
                        "text-color": "#667788",
                        "text-halo-color": "#080a0e",
                        "text-halo-width": 1.5,
                    },
                },
                {
                    id: "road_label_minor",
                    source: "sandiego",
                    "source-layer": "roads",
                    filter: [
                        "all",
                        ["==", "kind", "minor_road"],
                        ["has", "name"],
                    ],
                    type: "symbol",
                    minzoom: 14,
                    layout: {
                        "text-field": "{name}",
                        "text-font": ["Noto Sans Regular"],
                        "text-size": 10,
                        "symbol-placement": "line",
                        "symbol-spacing": 250,
                        "text-rotation-alignment": "map",
                        "text-max-angle": 25,
                    },
                    paint: {
                        "text-color": "#556677",
                        "text-halo-color": "#080a0e",
                        "text-halo-width": 1,
                    },
                },
                // ── Water Labels ──
                {
                    id: "water_label",
                    source: "sandiego",
                    "source-layer": "water",
                    filter: ["has", "name"],
                    type: "symbol",
                    minzoom: 11,
                    layout: {
                        "text-field": "{name}",
                        "text-font": ["Noto Sans Regular"],
                        "text-size": 11,
                        "text-letter-spacing": 0.15,
                    },
                    paint: {
                        "text-color": "#2a4466",
                        "text-halo-color": "#060d14",
                        "text-halo-width": 1,
                    },
                },
                // ── POI Labels ──
                {
                    id: "poi_label",
                    source: "sandiego",
                    "source-layer": "pois",
                    filter: ["has", "name"],
                    type: "symbol",
                    minzoom: 14,
                    layout: {
                        "text-field": "{name}",
                        "text-font": ["Noto Sans Regular"],
                        "text-size": 10,
                        "text-offset": [0, 0.8],
                        "text-anchor": "top",
                    },
                    paint: {
                        "text-color": "#556b5f",
                        "text-halo-color": "#080a0e",
                        "text-halo-width": 1,
                    },
                },
                // ── Place Labels (cities, towns, neighborhoods) ──
                {
                    id: "place_label_neighbourhood",
                    source: "sandiego",
                    "source-layer": "places",
                    type: "symbol",
                    filter: [
                        "in",
                        "kind",
                        "neighbourhood",
                        "suburb",
                        "locality",
                    ],
                    minzoom: 10,
                    layout: {
                        "text-field": "{name}",
                        "text-font": ["Noto Sans Regular"],
                        "text-size": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            10,
                            9,
                            13,
                            12,
                            15,
                            14,
                        ],
                        "text-transform": "uppercase",
                        "text-letter-spacing": 0.1,
                        "text-allow-overlap": true,
                    },
                    paint: {
                        "text-color": "#cccccc",
                        "text-halo-color": "#080a0e",
                        "text-halo-width": 1.5,
                    },
                },
                {
                    id: "place_label_town",
                    source: "sandiego",
                    "source-layer": "places",
                    type: "symbol",
                    filter: ["in", "kind", "town", "village", "hamlet"],
                    minzoom: 7,
                    layout: {
                        "text-field": "{name}",
                        "text-font": ["Noto Sans Medium"],
                        "text-size": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            7,
                            10,
                            10,
                            13,
                            14,
                            17,
                        ],
                        "text-transform": "uppercase",
                        "text-letter-spacing": 0.08,
                        "text-allow-overlap": true,
                    },
                    paint: {
                        "text-color": "#e0e0e0",
                        "text-halo-color": "#080a0e",
                        "text-halo-width": 2,
                    },
                },
                {
                    id: "place_label_city",
                    source: "sandiego",
                    "source-layer": "places",
                    type: "symbol",
                    filter: ["in", "kind", "city", "state", "country"],
                    minzoom: 4,
                    layout: {
                        "text-field": "{name}",
                        "text-font": ["Noto Sans Medium"],
                        "text-size": [
                            "interpolate",
                            ["linear"],
                            ["zoom"],
                            4,
                            12,
                            8,
                            16,
                            12,
                            22,
                        ],
                        "text-transform": "uppercase",
                        "text-letter-spacing": 0.15,
                        "text-allow-overlap": true,
                    },
                    paint: {
                        "text-color": "#ffffff",
                        "text-halo-color": "#050a08",
                        "text-halo-width": 3,
                    },
                },
            ],
        };

            map = new maplibregl.Map({
                container: mapContainer,
                style: themedMapStyle(style, darkMode),
                center: [-117.1611, 32.7157], // San Diego coordinates
                zoom: 10.8,
                minZoom: MIN_ZOOM,
                maxZoom: 18,
                maxPitch: 65,
                renderWorldCopies: false,
                hash: false,
                fadeDuration: 0,
                pixelRatio: Math.min(window.devicePixelRatio || 1, 2),
                maxTileCacheZoomLevels: 3,
            });

            map.setTransformConstrain(softConstrain);
            startResizeObserver();

            map.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), "top-right");

            // Add geolocate control to the map
            map.addControl(
                new maplibregl.GeolocateControl({
                    positionOptions: {
                        enableHighAccuracy: true,
                    },
                    trackUserLocation: true,
                }),
                "top-right",
            );

            if (isVisible) {
                startPolling();
            }

            map.on("load", () => {
                applyMapTheme(map, darkMode);
                mapStatus = "ready";
                mapError = "";
                scheduleMapResize();
            });

            map.on("error", (event) => {
                console.warn("MapTab: map resource failed to load", event?.error || event);
                // After load, a missing tile is not a failed map. Before it, the
                // style may still finish loading, which moves to ready.
                if (mapStatus !== "ready") {
                    mapStatus = "failed";
                    mapError = "Map tiles could not be loaded. Check your connection and try again.";
                }
            });

            // Close the active marker if the user clicks anywhere on the map
            map.on("click", () => {
                $activeMarkerId = null;
            });

            map.on("dragend", () => {
                snapBackToBounds(true);
            });
        }

        function startMap() {
            void initializeMap().catch((error) => {
                console.error("MapTab: failed to initialize map", error);
                if (isDestroyed) return;
                mapStatus = "failed";
                mapError = "The map could not start. Check your connection and try again.";
            });
        }

        retryMap = () => {
            if (mapStatus !== "failed") return;
            teardownMap();
            startMap();
        };

        startMap();

        return () => {
            isDestroyed = true;
            teardownMap();
        };
    });

    function teardownMap() {
        stopPolling();
        stopResizeObserver();
        if (!map) return;
        // Remove all markers before destroying map
        Object.values(markers).forEach((markerEntry) => {
            markerEntry.marker.remove();
            unmount(markerEntry.component);
        });
        markers = {};
        map.remove();
        map = undefined;
    }

    function updateMarkers(incidentsToRender) {
        if (!map || !incidentsToRender) return;

        const activeIds = new Set(incidentsToRender.map((i) => i.renderKey));

        // Remove old markers that are no longer active
        for (const [id, markerObj] of Object.entries(markers)) {
            if (!activeIds.has(id)) {
                markerObj.marker.remove();
                unmount(markerObj.component);
                delete markers[id];
            }
        }

        // Add or update markers
        incidentsToRender.forEach((inc) => {
            const dataKey = getMarkerDataKey(inc);
            if (!markers[inc.renderKey]) {
                // Create a container element for the Svelte component
                const el = document.createElement("div");

                // Instantiate the component using Svelte 5 mount()
                const component = mount(IncidentMarker, {
                    target: el,
                    props: { incident: inc },
                });

                // Create and add MapLibre marker
                const marker = new maplibregl.Marker({ element: el })
                    .setLngLat([inc.longitude, inc.latitude])
                    .addTo(map);

                markers[inc.renderKey] = { marker, component, element: el, dataKey };
            } else {
                const existing = markers[inc.renderKey];
                existing.marker.setLngLat([inc.longitude, inc.latitude]);
                if (existing.dataKey !== dataKey) {
                    // Unchanged polling results should not rebuild marker DOM.
                    unmount(existing.component);
                    existing.element.innerHTML = "";
                    existing.component = mount(IncidentMarker, {
                        target: existing.element,
                        props: { incident: inc },
                    });
                    existing.dataKey = dataKey;
                }
            }
        });
    }

    function panToIncident(incident) {
        if (map && incident.longitude != null && incident.latitude != null) {
            map.flyTo({
                center: [incident.longitude, incident.latitude],
                zoom: getIncidentFocusZoom(),
                duration: motionDuration(1200),
            });
            $activeMarkerId = incident.renderKey;
        }
    }

    function getSourceColor(source, darkMode) {
        if (source === "CHP") return darkMode ? "#ffc073" : "#985000";
        if (source === "SDPD") return darkMode ? "#9bb9ff" : "#315aaf";
        if (source === "SDSO") return darkMode ? "#81d4e8" : "#08758f";
        if (source === "SDFD") return darkMode ? "#ff9a9f" : "#b52c36";
        return darkMode ? "#c9cfda" : "#586578";
    }
</script>

<div class="map-layout">
    <div class="map-wrapper">
        <div class="map-container" bind:this={mapContainer}></div>
        {#if mapStatus === "loading"}
            <div class="map-status" role="status">Loading map…</div>
        {:else if mapStatus === "failed"}
            <div class="map-status error" role="alert">
                <p>{mapError}</p>
                <button class="map-retry" type="button" on:click={retryMap}>Try again</button>
            </div>
        {:else if mapStatus === "needs-reload"}
            <div class="map-status error" role="alert">
                <p>{mapError}</p>
                <button class="map-retry" type="button" on:click={() => location.reload()}>Reload page</button>
            </div>
        {/if}
        <div class="map-filters" role="group" aria-label="Incident sources on the map">
            {#each LAYER_FILTERS as { layer, label, sources }}
                <button
                    class="filter-btn"
                    class:active={enabledLayers[layer]}
                    aria-pressed={enabledLayers[layer]}
                    on:click={() => toggleLayer(layer)}
                    type="button"
                >
                    {#each sources as source}
                        <span class="filter-dot" style="--dot-color: {sourceColor(source)}"></span>
                    {/each}
                    {label}
                </button>
            {/each}
        </div>
        {#if commutes.length > 0}
            <div class="map-commutes" role="group" aria-label={t("commute.mapGroup")}>
                {#each commutes as commute (commute.id)}
                    <button class="filter-btn" class:active={commute.on} aria-pressed={commute.on} title={`${commute.from.name} → ${commute.to.name}`} on:click={() => onToggleCommute(commute)} type="button">
                        <Route size={15} aria-hidden="true" />
                        <span>{commuteLabel(commute, commutes)}</span>
                    </button>
                {/each}
            </div>
        {/if}
    </div>

    <div class="incident-log">
        <div class="log-header">
            <h2>Active incidents <span class="log-count">{activeIncidents.length}</span></h2>
        </div>
        <div class="log-list">
            {#each activeIncidents as incident (incident.renderKey)}
                <button
                    class="log-item"
                    class:selected={$activeMarkerId === incident.id || $activeMarkerId === incident.renderKey}
                    on:click={() => panToIncident(incident)}
                    type="button"
                    in:fade={{ duration: 200 }}
                >
                    <span class="log-item-header">
                        <span class="log-desc">{formatIncidentType(incident.type)}</span>
                        <span class="log-time">{formatTimeOnly(incident.timestamp)}</span>
                    </span>
                    <span class="log-loc">{incident.location}</span>
                    <span class="log-loc">
                        <span class="log-source" style="color: {getSourceColor(incident.source, darkMode)}">{incident.source || "Unknown"}</span>
                        {incidentArea(incident)}
                    </span>
                </button>
            {/each}
            {#if activeIncidents.length === 0}
                <div class="empty-log">{routes.length > 0 ? t("commute.mapEmpty", { count: routes.length }) : "No active incidents"}</div>
            {/if}
        </div>
    </div>
</div>

<style>
    .map-layout {
        display: flex;
        gap: 16px;
        height: calc(100dvh - var(--header-height) - 32px);
        min-height: 420px;
        margin-top: 16px;
    }

    .map-wrapper {
        position: relative;
        flex: 1;
        min-width: 0;
        overflow: hidden;
        border-radius: var(--radius-lg);
        background: var(--map-placeholder);
        /* Keep marker and control layers below the app's own bars. */
        isolation: isolate;
    }

    .map-container { width: 100%; height: 100%; }

    .map-status {
        position: absolute;
        left: 50%;
        top: 50%;
        z-index: 2;
        width: max-content;
        max-width: min(360px, calc(100% - 48px));
        padding: 14px 18px;
        transform: translate(-50%, -50%);
        border-radius: var(--radius-md);
        background: var(--bg-surface);
        color: var(--text-muted);
        box-shadow: var(--shadow-md);
        font-size: 0.9375rem;
        text-align: center;
        pointer-events: none;
    }

    .map-status.error { color: var(--text-main); pointer-events: auto; }
    .map-status p { margin: 0; }

    .map-retry {
        min-height: 44px;
        margin-top: 12px;
        padding: 0 18px;
        border: 0;
        border-radius: var(--radius-md);
        background: var(--button-bg);
        color: #fff;
        font-weight: 600;
        cursor: pointer;
    }

    .map-filters {
        position: absolute;
        top: 12px;
        left: 12px;
        z-index: 1;
        display: flex;
        flex-wrap: wrap;
        gap: 8px;
        max-width: calc(100% - 72px);
    }

    /* Below the agencies, scrolling sideways rather than covering more of the map. */
    .map-commutes {
        position: absolute;
        top: 52px;
        left: 0;
        z-index: 1;
        display: flex;
        gap: 8px;
        max-width: calc(100% - 60px);
        padding: 4px 12px 8px;
        overflow-x: auto;
        scrollbar-width: none;
    }

    .map-commutes .filter-btn { flex: none; max-width: 240px; }
    .map-commutes .filter-btn > :global(svg) { flex: none; }
    .map-commutes .filter-btn span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

    .filter-btn {
        position: relative;
        display: flex;
        align-items: center;
        gap: 5px;
        min-height: 36px;
        padding: 0 13px;
        border: 0;
        border-radius: 999px;
        background: var(--bg-surface);
        color: var(--text-muted);
        box-shadow: 0 1px 4px rgba(0, 0, 0, 0.2);
        font-size: 0.8125rem;
        font-weight: 500;
        cursor: pointer;
    }

    .filter-btn::after { content: ""; position: absolute; inset: -4px 0; }
    .filter-btn.active { color: var(--text-main); }

    .filter-btn.active > :global(svg) { color: var(--accent-primary); }

    .filter-dot {
        width: 9px;
        height: 9px;
        border: 1.5px solid var(--dot-color);
        border-radius: 50%;
    }

    .filter-btn.active .filter-dot { background: var(--dot-color); }
    .filter-dot + .filter-dot { margin-left: -3px; }

    :global(.maplibregl-map .maplibregl-ctrl-group) {
        overflow: hidden;
        border-radius: 10px;
        background: var(--bg-surface);
        box-shadow: 0 1px 4px rgba(0, 0, 0, 0.2);
    }

    :global(.maplibregl-map .maplibregl-ctrl-group button) { width: 40px; height: 40px; }
    :global(.maplibregl-map .maplibregl-ctrl-group button + button) { border-top: 1px solid var(--border-color); }
    :global(body.dark-mode .maplibregl-ctrl-icon) { filter: invert(1); }

    :global(.maplibregl-map .maplibregl-ctrl-attrib) { background: var(--bg-surface); color: var(--text-muted); }
    :global(.maplibregl-map .maplibregl-ctrl-attrib a) { color: var(--accent-primary); }
    :global(body.dark-mode .maplibregl-ctrl-attrib-button) { filter: invert(1); }

    .incident-log {
        width: 340px;
        flex: none;
        display: flex;
        flex-direction: column;
        overflow: hidden;
        border-radius: var(--radius-lg);
        background: var(--bg-surface);
        box-shadow: var(--shadow-sm);
    }

    .log-header { padding: 14px 16px; border-bottom: 1px solid var(--border-color); }
    h2 { margin: 0; font-size: 1.0625rem; font-weight: 600; }
    .log-count { margin-left: 4px; color: var(--text-muted); font-weight: 400; }

    .log-list { flex: 1; overflow-y: auto; padding: 6px; }

    .log-item {
        display: block;
        width: 100%;
        padding: 10px;
        border: 0;
        border-radius: var(--radius-sm);
        background: transparent;
        color: var(--text-main);
        text-align: left;
        cursor: pointer;
    }

    .log-item:hover { background: var(--hover-bg); }
    .log-item.selected { background: var(--primary-lightest); }
    .log-item:focus-visible { outline-offset: -3px; }

    .log-item-header { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
    .log-desc { font-weight: 600; }
    .log-time { flex: none; color: var(--text-muted); font-size: 0.8125rem; font-variant-numeric: tabular-nums; }

    .log-desc,
    .log-loc { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
    .log-loc { display: block; color: var(--text-muted); font-size: 0.8125rem; }
    .log-source { font-weight: 600; }

    .empty-log { padding: 48px 16px; color: var(--text-muted); text-align: center; }

    @media (max-width: 1023px) {
        .incident-log { display: none; }
    }

    @media (max-width: 650px) {
        .map-layout {
            height: calc(100dvh - var(--header-height) - var(--tabbar-height));
            min-height: 320px;
            margin: 0;
        }

        .map-wrapper { border-radius: 0; }
        .filter-btn { padding: 0 11px; }
    }
</style>
