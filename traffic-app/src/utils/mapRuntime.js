const PMTILES_PROTOCOL = "pmtiles";

export const PMTILES_URL = "/map_tiles/sandiego.pmtiles";

let librariesPromise = null;
let protocolRegistered = false;

/**
 * Load MapLibre (with its stylesheet) and PMTiles once and keep one shared PMTiles protocol/cache for
 * every full-size and incident map in the application.
 */
export function loadMapLibraries() {
    if (!librariesPromise) {
        librariesPromise = Promise.all([
            import("maplibre-gl"),
            import("pmtiles"),
            // Loaded with the library so the feed's first paint doesn't wait on it.
            import("maplibre-gl/dist/maplibre-gl.css"),
        ])
            .then(([maplibreModule, pmtilesModule]) => {
                const maplibregl = maplibreModule.default;

                if (!protocolRegistered) {
                    const protocol = new pmtilesModule.Protocol();
                    maplibregl.addProtocol(PMTILES_PROTOCOL, protocol.tile);
                    protocolRegistered = true;
                }

                return { maplibregl };
            })
            .catch((error) => {
                // Don't keep the rejected promise. Browsers cache a failed module
                // fetch until reload, so this mostly helps failures in the setup
                // above; callers should still treat a rejection as lasting.
                librariesPromise = null;
                throw error;
            });
    }

    return librariesPromise;
}
