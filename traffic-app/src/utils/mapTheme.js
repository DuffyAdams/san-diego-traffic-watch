// The same restrained cartographic palette is used by the overview and previews.
const palettes = {
    light: {
        background: '#e9eef3', earth: '#edf0f2', landcover: '#dce9dd', park: '#d4e5d8',
        industrial: '#e3e6e8', school: '#e6e8ef', water: '#c9dce7', boundary: '#aebeb8',
        building: '#d5dce1', minor: '#ffffff', medium: '#d2d9df', major: '#bdcbd7',
        highwayCasing: '#a9bed0', highway: '#e4edf3', roadLabel: '#657583',
        highwayLabel: '#536c80', waterLabel: '#63879b', place: '#384b5c', halo: '#f5f7f8',
    },
    dark: {
        background: '#161c25', earth: '#1e2530', landcover: '#26372f', park: '#2a3d34',
        industrial: '#292e36', school: '#292d3a', water: '#1a303f', boundary: '#435b50',
        building: '#343f4e', minor: '#3b4655', medium: '#4b596a', major: '#65778a',
        highwayCasing: '#43596e', highway: '#8da8bd', roadLabel: '#a4b3c2',
        highwayLabel: '#c2d2de', waterLabel: '#87adbf', place: '#d8e1e8', halo: '#1b232d',
    },
};

function themePaint(darkMode) {
    const p = palettes[darkMode ? 'dark' : 'light'];
    return {
        background: { 'background-color': p.background },
        earth: { 'fill-color': p.earth },
        landcover: { 'fill-color': p.landcover },
        landuse_park: { 'fill-color': p.park },
        landuse_industrial: { 'fill-color': p.industrial },
        landuse_school: { 'fill-color': p.school },
        water: { 'fill-color': p.water },
        boundaries: { 'line-color': p.boundary },
        buildings: { 'fill-extrusion-color': p.building },
        road_other: { 'line-color': p.minor },
        road_minor: { 'line-color': p.minor },
        road_medium: { 'line-color': p.medium },
        road_major: { 'line-color': p.major },
        road_highway_casing: { 'line-color': p.highwayCasing },
        road_highway: { 'line-color': p.highway },
        road_label_highway: { 'text-color': p.highwayLabel, 'text-halo-color': p.halo },
        road_label_major: { 'text-color': p.roadLabel, 'text-halo-color': p.halo },
        road_label_minor: { 'text-color': p.roadLabel, 'text-halo-color': p.halo },
        road_label_named: { 'text-color': p.roadLabel, 'text-halo-color': p.halo },
        water_label: { 'text-color': p.waterLabel, 'text-halo-color': p.halo },
        poi_label: { 'text-color': p.roadLabel, 'text-halo-color': p.halo },
        place_label_neighbourhood: { 'text-color': p.place, 'text-halo-color': p.halo },
        place_label_town: { 'text-color': p.place, 'text-halo-color': p.halo },
        place_label_city: { 'text-color': p.place, 'text-halo-color': p.halo },
    };
}

export function themedMapStyle(style, darkMode) {
    const paint = themePaint(darkMode);
    return {
        ...style,
        name: `San Diego Watch ${darkMode ? 'Dark' : 'Light'}`,
        layers: style.layers.map(layer => ({
            ...layer,
            paint: { ...layer.paint, ...paint[layer.id] },
        })),
    };
}

// Updating paint keeps the camera, tiles, markers and interaction state intact.
export function applyMapTheme(map, darkMode) {
    if (!map?.getStyle()) return;
    for (const [id, properties] of Object.entries(themePaint(darkMode))) {
        if (!map.getLayer(id)) continue;
        for (const [property, value] of Object.entries(properties)) {
            map.setPaintProperty(id, property, value);
        }
    }
}
