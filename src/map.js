import maplibregl from 'maplibre-gl';
import * as pmtiles from 'pmtiles';
import mlcontour from 'maplibre-contour';
import { state, hidden, RISK_LAYER_ENABLED, SHOW_ALL_UNITS, TERRAIN_ENABLED, SATELLITE_ENABLED } from './state.js';
import { GROUPS, findParentUnit, agencyColors, getAgencyLabel } from './data.js';
import { showTooltip, hideTooltip, openInfoPanel, closeInfoPanel } from './ui.js';

let map;

export function getMap() { return map; }

// ── Topo + 3D terrain (TERRAIN_ENABLED) ──────────────────────────────────────
// One free, keyless elevation source (AWS Terrain Tiles, terrarium encoding)
// feeds 3D terrain, hillshade and contour lines through maplibre-contour's
// shared cache, so each DEM tile is downloaded once.
const DEM_URL = "https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png";
const TILT_ZOOM = 9;     // zoomed in past this → tilt into 3D
const FLAT_ZOOM = 7;     // zoomed out past this → back to flat
const TILT_PITCH = 60;
const MAX_PITCH = 75;            // lets users tilt further by hand (right-drag / ctrl-drag)
const TERRAIN_EXAGGERATION = 2;  // vertical stretch; higher = mountains rise more
let demSource = null;

// USGS National Map orthoimagery: public domain, no key, CORS-enabled, US coverage only.
const SATELLITE_URL = "https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/tile/{z}/{y}/{x}";
// Unit tint: lighter over imagery so the ground shows through.
const FILL_OPACITY = SATELLITE_ENABLED ? 0.18 : 0.35;

// Darken a hex color (#rrggbb) by factor f (0–1).
function darken(hex, f = 0.45) {
  const c = i => Math.round(parseInt(hex.slice(i, i + 2), 16) * f).toString(16).padStart(2, "0");
  return `#${c(1)}${c(3)}${c(5)}`;
}

// Layers that should suppress the "click empty space → close panel" behavior.
// news.js pushes its layer IDs here after they're created.
export const interactiveLayers = ["padus-fill"];

// Returns true if the feature is large enough on-screen to be worth hovering.
function isLargeEnoughToHover(feature) {
  const acres = parseFloat(feature.properties.GIS_Acres);
  if (!acres || isNaN(acres)) return false;
  const minAcres = 50 * Math.pow(2, Math.max(0, 12 - map.getZoom()) * 1.5);
  return acres >= minAcres;
}

// Features whose geometries cross the antimeridian and render as a full-width band.
// These are legitimate units but need antimeridian-aware reprojection in the pipeline.
// TODO: fix in build_national_geojson.py and remove this list.
const BAD_GEOMETRY_UNITS = [
  "Papahanaumokuakea Marine National Monument",  // HI — lon_span 360°
  "Alaska Maritime National Wildlife Refuge",     // AK — lon_span ~358°
  "Aleutian Islands Wilderness Area",             // AK — lon_span ~358°
];

// By default only draw units that have at least one matched news story.
// SHOW_ALL_UNITS (state.js) = true drops that clause and draws every unit.
export function buildVisibilityFilter() {
  const filters = [
    ["!", ["in", ["get", "Unit_Nm"], ["literal", BAD_GEOMETRY_UNITS]]]
  ];
  if (!SHOW_ALL_UNITS) {
    filters.push(["in", ["get", "Unit_Nm"], ["literal", Object.keys(state.storiesByUnit)]]);
  }
  if (hidden.size > 0) {
    const allowedNames = [];
    for (const g of GROUPS) {
      if (g && !hidden.has(g.id)) allowedNames.push(...g.names);
    }
    filters.push(["in", ["get", "Mang_Name"], ["literal", allowedNames]]);
  }
  if (filters.length === 1) return filters[0];
  return ["all", ...filters];
}

// Feature-state flags (set by setHoveredUnit / setSelectedUnit); LIT = either.
const HOVERED = ["boolean", ["feature-state", "hover"], false];
const SELECTED = ["boolean", ["feature-state", "selected"], false];
const LIT = ["any", HOVERED, SELECTED];
// PAD-US designations (wilderness, roadless, etc.) overlap the units they sit in:
// drawn as faint dashed lines only, so real unit boundaries stay readable.
const IS_DESIGNATION = ["==", ["get", "Category"], "Designation"];
const NOT_DESIGNATION = ["!=", ["get", "Category"], "Designation"];

export function applyVisibility() {
  if (!map || !map.getLayer("padus-fill")) return;
  const f = buildVisibilityFilter();
  for (const id of ["padus-fill", "padus-casing", "padus-outline"]) {
    if (map.getLayer(id)) map.setFilter(id, ["all", f, NOT_DESIGNATION]);
  }
  if (map.getLayer("padus-halo")) map.setFilter("padus-halo", f);
  if (map.getLayer("padus-designation-line")) map.setFilter("padus-designation-line", ["all", f, IS_DESIGNATION]);

  const riskVis = state.showRiskLayer ? "visible" : "none";
  for (const id of ["padus-risk-blob", "padus-exact-risk-fill", "padus-exact-risk-border", "padus-fws-selected"]) {
    if (map.getLayer(id)) map.setLayoutProperty(id, "visibility", riskVis);
  }

  // Update the mode banner so it's always clear what the map is showing
  updateModeBanner();
}

function updateModeBanner() {
  const banner = document.getElementById("map-mode-banner");
  if (!banner) return;
  const totalGroups = GROUPS.filter(Boolean).length;
  const allVisible = hidden.size === 0;
  const noneVisible = hidden.size >= totalGroups;
  const riskOn = state.showRiskLayer;

  if (noneVisible && riskOn) {
    banner.textContent = "Showing at-risk lands only";
    banner.className = "map-mode-banner mode-risk";
    banner.style.display = "block";
  } else if (!allVisible && !noneVisible) {
    banner.textContent = "Some agencies hidden";
    banner.className = "map-mode-banner mode-partial";
    banner.style.display = "block";
  } else if (SHOW_ALL_UNITS) {
    banner.style.display = "none";
  } else {
    // Endangered-only mode: always showing a filtered subset, so the banner stays up
    // even when no agencies are hidden and the (frozen) risk layer isn't active.
    banner.textContent = "Showing only land units with news coverage";
    banner.className = "map-mode-banner mode-risk";
    banner.style.display = "block";
  }
}

// Highlight one unit (all its parts share Unit_Nm, promoted to the feature id).
// feature-state only repaints; setFilter / setPaintProperty would re-tile.
function setHoveredUnit(unit) {
  if (unit === state.hoveredUnit) return;
  if (state.hoveredUnit) map.setFeatureState({ source: "padus", sourceLayer: "padus", id: state.hoveredUnit }, { hover: false });
  if (unit) map.setFeatureState({ source: "padus", sourceLayer: "padus", id: unit }, { hover: true });
  state.hoveredUnit = unit;
  map.getCanvas().style.cursor = unit ? "pointer" : "";
}

function setSelectedUnit(unit) {
  if (unit === state.selectedUnit) return;
  if (state.selectedUnit) map.setFeatureState({ source: "padus", sourceLayer: "padus", id: state.selectedUnit }, { selected: false });
  if (unit) map.setFeatureState({ source: "padus", sourceLayer: "padus", id: unit }, { selected: true });
  state.selectedUnit = unit;
}

// Floating 3D label: a name card on a stem standing above a ground point.
// MapLibre markers sit on the terrain surface, so the stem rises from the land itself.
let unitLabel = null;
function showUnitLabel(lngLat, name, agencyCode) {
  hideUnitLabel();
  const el = document.createElement("div");
  el.style.cssText = "display:flex;flex-direction:column;align-items:center;pointer-events:none";
  const card = document.createElement("div");
  card.style.cssText = "background:#fff;border-radius:6px;padding:6px 10px;box-shadow:0 2px 10px rgba(0,0,0,.4);" +
    "font:500 13px/1.3 system-ui,sans-serif;color:#1d2a14;white-space:nowrap;text-align:center";
  card.textContent = name;
  const sub = document.createElement("div");
  sub.style.cssText = "font-weight:400;font-size:11px;color:#5a6452";
  sub.textContent = getAgencyLabel(agencyCode);
  card.appendChild(sub);
  const stem = document.createElement("div");
  stem.style.cssText = "width:2px;height:70px;background:#fff;box-shadow:0 0 3px rgba(0,0,0,.7)";
  const dot = document.createElement("div");
  dot.style.cssText = "width:8px;height:8px;border-radius:50%;background:#fff;border:1.5px solid #0e140c;margin-top:-1px";
  el.append(card, stem, dot);
  unitLabel = new maplibregl.Marker({ element: el, anchor: "bottom", offset: [0, 5] }).setLngLat(lngLat).addTo(map);
}

function hideUnitLabel() {
  if (unitLabel) { unitLabel.remove(); unitLabel = null; }
}

export function updateSelectedFilter(unitName, riskLevel = null, agencyCode = null) {
  if (!map || !map.getLayer("padus-fws-selected")) return;
  setSelectedUnit(unitName || null);
  if (!unitName) hideUnitLabel();
  map.setFilter("padus-fws-selected", ["==", ["get", "Unit_Nm"], unitName || ""]);

  // Risk border colors (vivid saturated) → darken for visibility
  const rlStr = riskLevel ? String(riskLevel) : null;
  const RISK_BORDER = { "1": "#C88A20", "2": "#C07010", "3": "#B05000", "4": "#992200", "5": "#880000",
                        "Administrative": "#2A5A80", "Baseline": "#666666" };
  // Agency colors → darkened 55%
  const baseColor = (agencyCode && agencyColors[agencyCode]) ? agencyColors[agencyCode] : "#888888";
  let color = darken(baseColor, 0.55);
  if (rlStr && RISK_BORDER[rlStr]) color = RISK_BORDER[rlStr];

  map.setPaintProperty("padus-fws-selected", "line-color", color);
  map.setPaintProperty("padus-fws-selected", "line-width", rlStr ? 5 : 4);
  map.setPaintProperty("padus-fws-selected", "line-opacity", 1);
}

function clearHover() {
  if (!state.hoveredAgency) return;
  if (state.rowsByName && state.rowsByName[state.hoveredAgency]) {
    state.rowsByName[state.hoveredAgency].classList.remove("hovered");
  }
  state.hoveredAgency = null;
}

// With terrain on, always lands at least at TILT_ZOOM, tilted — big units are
// viewed from their center rather than fit whole.
// zoomInOnly: skip the move if we're already at or past the target zoom
// (clicking a unit while zoomed into part of it shouldn't zoom back out).
// label: { name, agency } shows the floating label at the unit's center and selects it (used by search).
export function flyToUnit(bounds, { zoomInOnly = false, label = null, ...options } = {}) {
  if (!map || !bounds || bounds.length < 4) return;
  const cam = map.cameraForBounds([[bounds[0], bounds[1]], [bounds[2], bounds[3]]], { padding: 80, maxZoom: 11, ...options });
  if (!cam) return;
  if (label) {
    setSelectedUnit(label.name);
    showUnitLabel(cam.center, label.name, label.agency);
  }
  const zoom = TERRAIN_ENABLED ? Math.max(cam.zoom, TILT_ZOOM) : cam.zoom;
  if (zoomInOnly && zoom <= map.getZoom() + 0.25) return;
  map.flyTo({ ...cam, zoom, pitch: TERRAIN_ENABLED ? TILT_PITCH : 0, essential: true });
}

// Bounding box [w, s, e, n] of a unit from the PAD-US features currently loaded.
function unitBounds(unitName) {
  let w = 180, s = 90, e = -180, n = -90;
  const walk = c => {
    if (typeof c[0] === "number") { w = Math.min(w, c[0]); e = Math.max(e, c[0]); s = Math.min(s, c[1]); n = Math.max(n, c[1]); }
    else c.forEach(walk);
  };
  for (const f of map.querySourceFeatures("padus", { sourceLayer: "padus", filter: ["==", ["get", "Unit_Nm"], unitName] })) {
    walk(f.geometry.coordinates);
  }
  return w <= e ? [w, s, e, n] : null;
}

// Flat at national zoom, tilted when zoomed in. Only acts when crossing a
// threshold, so a pitch the user sets by hand is left alone in between.
function autoTilt() {
  const z = map.getZoom();
  if (z >= TILT_ZOOM && map.getPitch() < 5) map.easeTo({ pitch: TILT_PITCH, duration: 800 });
  else if (z < FLAT_ZOOM && map.getPitch() > 0) map.easeTo({ pitch: 0, bearing: 0, duration: 800 });
}

// Calmer, paper-toned basemap: muted water, quieter roads, and (with terrain on)
// no baked-in relief raster, since live hillshade replaces it.
function calmBasemap(map) {
  for (const layer of map.getStyle().layers) {
    const src = layer["source-layer"];
    if (src === "water" && layer.type === "fill") map.setPaintProperty(layer.id, "fill-color", "#c6d6d8");
    if (src === "waterway" && layer.type === "line") map.setPaintProperty(layer.id, "line-color", "#a9c2c7");
    if (src === "transportation" && layer.type === "line") map.setPaintProperty(layer.id, "line-opacity", 0.55);
  }
  if (TERRAIN_ENABLED && map.getLayer("natural_earth")) map.removeLayer("natural_earth");
}

// Satellite imagery, placed under roads and labels (hybrid look).
function addSatellite(map) {
  const roads = map.getStyle().layers.find(l => l["source-layer"] === "transportation");
  map.addSource("satellite", {
    type: "raster",
    tiles: [SATELLITE_URL],
    tileSize: 256,
    maxzoom: 17,
    attribution: "Imagery: USGS The National Map, USDA"
  });
  map.addLayer({
    id: "satellite",
    type: "raster",
    source: "satellite",
    // Muted so boundaries and labels stand out against the photo.
    paint: { "raster-saturation": -0.35, "raster-brightness-max": 0.78, "raster-contrast": 0.05 }
  }, roads ? roads.id : undefined);
}

// Terrain, hillshade and sky. Hillshade sits under roads so they stay legible;
// it's skipped over satellite imagery, which already has real shadows.
function addTerrain(map) {
  const dem = { type: "raster-dem", tiles: [demSource.sharedDemProtocolUrl], encoding: "terrarium", tileSize: 256, maxzoom: 13 };
  map.addSource("terrain-dem", dem);
  map.setTerrain({ source: "terrain-dem", exaggeration: TERRAIN_EXAGGERATION });
  // Over imagery: muted blue-gray haze kept near the horizon (fog-ground-blend:
  // 0 = from map center, 1 = horizon only) so tilting doesn't wash the photos out.
  // Over the paper basemap: cream fog that matches the background.
  map.setSky(SATELLITE_ENABLED ? {
    "sky-color": "#8fb4cf",
    "horizon-color": "#b9c6cc",
    "fog-color": "#8a979b",
    "sky-horizon-blend": 0.5,
    "horizon-fog-blend": 0.5,
    "fog-ground-blend": 0.85
  } : {
    "sky-color": "#c9dbe6",
    "horizon-color": "#efe7d6",
    "fog-color": "#efe7d6",
    "sky-horizon-blend": 0.5,
    "horizon-fog-blend": 0.6,
    "fog-ground-blend": 0.4
  });
  if (SATELLITE_ENABLED) return;
  map.addSource("hillshade-dem", dem);
  const roads = map.getStyle().layers.find(l => l["source-layer"] === "transportation");
  map.addLayer({
    id: "hillshade",
    type: "hillshade",
    source: "hillshade-dem",
    paint: {
      "hillshade-exaggeration": 0.4,
      "hillshade-shadow-color": "#473b2a",
      "hillshade-highlight-color": "#fffaf0",
      "hillshade-accent-color": "#5c4d38"
    }
  }, roads ? roads.id : undefined);
}

// Contour lines in feet, denser as you zoom in; index lines get elevation labels.
function addContours(map) {
  map.addSource("contours", {
    type: "vector",
    tiles: [demSource.contourProtocolUrl({
      multiplier: 3.28084,
      thresholds: { 9: [500, 2000], 10: [200, 1000], 11: [200, 1000], 12: [100, 500], 13: [100, 500], 14: [50, 200], 15: [20, 100] },
      elevationKey: "ele",
      levelKey: "level",
      contourLayer: "contours"
    })],
    maxzoom: 15
  });
  map.addLayer({
    id: "contour-lines",
    type: "line",
    source: "contours",
    "source-layer": "contours",
    minzoom: 9,
    paint: {
      "line-color": SATELLITE_ENABLED ? "#f3ead8" : "#8b7355",
      "line-opacity": ["interpolate", ["linear"], ["zoom"],
        11.5, ["match", ["get", "level"], 1, 0.3, 0],
        12.5, ["match", ["get", "level"], 1, 0.35, 0.15]],
      "line-width": ["match", ["get", "level"], 1, 1, 0.6]
    }
  });
  map.addLayer({
    id: "contour-labels",
    type: "symbol",
    source: "contours",
    "source-layer": "contours",
    minzoom: 12,
    filter: ["==", ["get", "level"], 1],
    layout: {
      "symbol-placement": "line",
      "text-field": ["concat", ["number-format", ["get", "ele"], {}], "'"],
      "text-font": ["Noto Sans Regular"],
      "text-size": 10
    },
    paint: SATELLITE_ENABLED
      ? { "text-color": "#f3ead8", "text-halo-color": "#2b2a24", "text-halo-width": 1.2 }
      : { "text-color": "#7a6446", "text-halo-color": "#f2e9d8", "text-halo-width": 1.2 }
  });
}

// Liberty style layer IDs that color land by class (forest, park, wetland,
// residential, etc). We show land status through our own PAD-US layer, so
// the basemap underneath should be a flat beige with no competing land
// coloring. The natural_earth shaded-relief raster is left in place — it's
// terrain shading, not land classification.
const BASEMAP_LAND_COLOR_LAYERS = [
  "park",
  "park_outline",
  "landuse_residential",
  "landcover_wood",
  "landcover_grass",
  "landcover_ice",
  "landcover_wetland",
  "landuse_pitch",
  "landuse_track",
  "landuse_cemetery",
  "landuse_hospital",
  "landuse_school",
  "landcover_sand"
];

function stripBasemapLandColor(map) {
  for (const id of BASEMAP_LAND_COLOR_LAYERS) {
    if (map.getLayer(id)) map.removeLayer(id);
  }
  if (map.getLayer("background")) {
    map.setPaintProperty("background", "background-color", "#f2e9d8");
  }
}

export function initMap() {
  const protocol = new pmtiles.Protocol();
  maplibregl.addProtocol("pmtiles", protocol.tile);
  if (TERRAIN_ENABLED) {
    demSource = new mlcontour.DemSource({ url: DEM_URL, encoding: "terrarium", maxzoom: 13, worker: true });
    demSource.setupMaplibre(maplibregl);
  }

  map = new maplibregl.Map({
    container: "map",
    style: "https://tiles.openfreemap.org/styles/liberty",
    maxPitch: MAX_PITCH,
    center: [-98.5, 39.5],   // continental US center
    zoom: 4,
    // Proactive loading settings
    maxTileCacheSize: 1000,   // Significantly larger cache for national-scale panning
    prefetchZoomDelta: 2,     // Load tiles 2 zoom levels ahead for smoother zooming
    renderWorldCopies: true,
    collectResourceTiming: true,
    localIdeographFontFamily: 'sans-serif',
    transformRequest: (url) => {
      return { url };
    }
  });

  // Show/hide a loading indicator while tiles are fetching
  const loadingEl = document.createElement("div");
  loadingEl.id = "map-loading";
  loadingEl.textContent = "Loading…";
  document.getElementById("map").appendChild(loadingEl);

  map.on("dataloading", () => { loadingEl.classList.add("visible"); });
  map.on("idle",        () => { loadingEl.classList.remove("visible"); });

  map.on("load", () => {
    stripBasemapLandColor(map);
    calmBasemap(map);
    if (SATELLITE_ENABLED) addSatellite(map);
    if (TERRAIN_ENABLED) {
      addTerrain(map);
      map.on("zoomend", autoTilt);
    }

    // Agency color per unit, shared by the fill and its halo.
    const agencyColorExpr = ["match", ["get", "Mang_Name"], ...Object.entries(agencyColors).flat(), "#CCCCCC"];

    map.addSource("padus", {
      type: "vector",
      url: "pmtiles://https://pub-bdc2c7b1ac9a4433b370860680b9321f.r2.dev/pad-us-national.pmtiles",
      promoteId: "Unit_Nm"   // feature id for hover feature-state
    });

    map.addLayer({
      id: "padus-fill",
      type: "fill",
      source: "padus",
      "source-layer": "padus",
      layout: {
        // Smaller parcels (fewer acres) get a higher sort key → rendered on top
        // so they are never visually buried under a larger neighbor.
        "fill-sort-key": ["*", -1, ["coalesce", ["get", "GIS_Acres"], 0]]
      },
      paint: {
        "fill-color": agencyColorExpr,
        // Light tint so imagery/hillshade reads through; selected/hovered stronger.
        "fill-opacity": ["case", SELECTED, FILL_OPACITY + 0.2, HOVERED, FILL_OPACITY + 0.12, FILL_OPACITY]
      }
    });

    map.addLayer({
      id: "padus-designation-line",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      minzoom: 8,
      filter: IS_DESIGNATION,
      paint: {
        "line-color": SATELLITE_ENABLED ? "#efe8cf" : "#6b5a3e",
        "line-width": 1,
        "line-opacity": 0.55,
        "line-dasharray": [3, 3]
      }
    });

    // Glow only on the hovered/selected unit (white when selected); feature-state, no re-tiling.
    map.addLayer({
      id: "padus-halo",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      layout: { "line-join": "round" },
      paint: {
        "line-color": ["case", SELECTED, "#ffffff", agencyColorExpr],
        "line-width": ["interpolate", ["linear"], ["zoom"], 4, 6, 8, 9, 12, 12],
        "line-opacity": ["case", LIT, 0.45, 0]
      }
    });

    // Dark casing under every edge: the line reads on light or dark ground.
    map.addLayer({
      id: "padus-casing",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      layout: { "line-join": "round" },
      paint: {
        "line-color": "#0e140c",
        "line-width": ["interpolate", ["linear"], ["zoom"], 4, 1.6, 8, 3, 12, 5],
        "line-opacity": SATELLITE_ENABLED ? 0.55 : 0.25
      }
    });

    // Crisp edge in the agency color (darkened on paper, bright on imagery); white when lit.

    map.addLayer({
      id: "padus-outline",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      layout: { "line-join": "round" },
      paint: {
        "line-color": ["case", LIT, "#ffffff",
          SATELLITE_ENABLED ? agencyColorExpr
            : ["match", ["get", "Mang_Name"], ...Object.entries(agencyColors).flatMap(([k, v]) => [k, darken(v, 0.6)]), "#888888"]],
        "line-width": ["interpolate", ["linear"], ["zoom"],
          4, ["case", LIT, 2, 0.6],
          8, ["case", LIT, 2.5, 1.2],
          12, ["case", LIT, 3.5, 2]],
        "line-opacity": ["case", LIT, 1, 0.9]
      }
    });

    if (TERRAIN_ENABLED) addContours(map);

    // ── Agency colors (same palette as padus-fill) ────────────────────────────
    const RISK_COLORS = {
      "1": "#F0B87A", "2": "#EFA060", "3": "#E87850",
      "4": "#E05040", "5": "#E06060",
      "Administrative": "#7BAFD4", "Baseline": "#BBBBBB",
    };

    // ── Canvas hatch pattern generator ────────────────────────────────────────
    function createHatchPattern(agencyColor, riskColor, size = 64) {
      const canvas = document.createElement("canvas");
      canvas.width = size; canvas.height = size;
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = agencyColor;
      ctx.fillRect(0, 0, size, size);
      ctx.strokeStyle = riskColor;
      ctx.lineWidth = size / 10;
      ctx.lineCap = "square";
      ctx.beginPath();
      ctx.moveTo(-size / 2, size / 2);  ctx.lineTo(size / 2, -size / 2);
      ctx.moveTo(0, size);              ctx.lineTo(size, 0);
      ctx.moveTo(size / 2, size * 1.5); ctx.lineTo(size * 1.5, size / 2);
      ctx.stroke();
      return { width: size, height: size, data: new Uint8Array(ctx.getImageData(0, 0, size, size).data) };
    }

    // Pre-generate all agency × risk-level pattern images
    const ALL_AGENCIES = Object.keys(agencyColors);
    const ALL_RISK_LEVELS = Object.keys(RISK_COLORS);
    for (const agency of ALL_AGENCIES) {
      for (const level of ALL_RISK_LEVELS) {
        const id = `hatch-${agency}-${level}`;
        if (!map.hasImage(id)) {
          map.addImage(id, createHatchPattern(
            agencyColors[agency] || "#CCCCCC",
            RISK_COLORS[level]    || "#E08080"
          ), { pixelRatio: 4 });
        }
      }
    }

    // RISK_LAYER_ENABLED: source + all three risk layers are skipped when flag is false.
    // Search "RISK_LAYER_ENABLED" to find every touch point.
    if (RISK_LAYER_ENABLED) {
      map.addSource("at-risk", {
        type: "geojson",
        data: "/data/at-risk.geojson"
      });
    }

    // ── Distant blob hatch (fades OUT as you zoom in to state level ~zoom 6) ──
    if (RISK_LAYER_ENABLED) map.addLayer({
      id: "padus-risk-blob",
      type: "fill",
      source: "at-risk",
      layout: { visibility: "visible" },
      paint: {
        "fill-pattern": [
          "concat", "hatch-",
          ["coalesce", ["get", "agency"], "BLM"],
          "-",
          ["to-string", ["get", "risk_level"]]
        ],
        "fill-opacity": [
          "interpolate", ["linear"], ["zoom"],
          4, 0.85,
          8, 0.85,
          10.5, 0 // More gradual fade out to allow exact layer to take over
        ]
      }
    });
    map.addLayer({
      id: "padus-fws-selected",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      filter: ["==", ["get", "Unit_Nm"], ""],
      paint: { "line-color": "#ffffff", "line-width": 3.5, "line-opacity": 1 }
    });

    applyVisibility();

    // RISK_LAYER_ENABLED: exact-parcel risk layers (padus-exact-risk-fill / border) skipped when false
    if (RISK_LAYER_ENABLED) {
      fetch("/data/at-risk.geojson")
        .then(res => res.json())
        .then(data => {
          const infoByUnit = {}; // unit_nm → { agency, risk_level }
          if (data.features) {
            data.features.forEach(f => {
              const { unit_nm, agency, risk_level } = f.properties;
              if (unit_nm && risk_level) {
                infoByUnit[unit_nm] = { agency: agency || "BLM", level: String(risk_level) };
              }
            });
          }

          const units = Object.keys(infoByUnit);
          if (units.length === 0) return;

          // Build match expressions for pattern name and border color per unit
          const patternExpr = ["match", ["get", "Unit_Nm"]];
          const borderColorExpr = ["match", ["get", "Unit_Nm"]];
          const borderWidthExpr = ["match", ["get", "Unit_Nm"]];

          for (const unit of units) {
            const { agency, level } = infoByUnit[unit];
            const safeAgency = agencyColors[agency] ? agency : "BLM";
            const safeLevel  = RISK_COLORS[level]    ? level  : "1";
            patternExpr.push(unit, `hatch-${safeAgency}-${safeLevel}`);

            const bColor = RISK_COLORS[level] || "#555555";
            const bWidth = ({ "1": 1.5, "2": 2, "3": 3, "4": 4, "5": 5 })[level] || 2;
            borderColorExpr.push(unit, bColor);
            borderWidthExpr.push(unit, bWidth);
          }
          patternExpr.push(""); // fallback → empty string skips the pattern
          borderColorExpr.push("rgba(0,0,0,0)");
          borderWidthExpr.push(0);

          const riskVis = state.showRiskLayer ? "visible" : "none";

          // Exact hatch fill — fades IN as zoom rises through 6–8
          map.addLayer({
            id: "padus-exact-risk-fill",
            type: "fill",
            source: "padus",
            "source-layer": "padus",
            layout: { visibility: riskVis },
            filter: ["in", ["get", "Unit_Nm"], ["literal", units]],
            paint: {
              "fill-pattern": patternExpr,
              "fill-opacity": [
                "interpolate", ["linear"], ["zoom"],
                8, 0,
                10, 0.95
              ]
            }
          }, "padus-fws-selected");

          // Subtle risk-colored border on exact parcels — fades in at zoom 7
          map.addLayer({
            id: "padus-exact-risk-border",
            type: "line",
            source: "padus",
            "source-layer": "padus",
            layout: { visibility: riskVis },
            filter: ["in", ["get", "Unit_Nm"], ["literal", units]],
            paint: {
              "line-color": borderColorExpr,
              "line-width": [
                "interpolate", ["linear"], ["zoom"],
                7, ["*", 0.4, borderWidthExpr],
                11, borderWidthExpr
              ],
              "line-opacity": [
                "interpolate", ["linear"], ["zoom"],
                8, 0,
                10, 0.85
              ]
            }
          }, "padus-fws-selected");
        })
        .catch(err => console.error("Failed to load at-risk exact layers", err));
    }

    // Hover interactions
    map.on("mousemove", "padus-fill", (e) => {
      const feature = e.features[0];
      const agency  = feature.properties.Mang_Name;
      const unit    = feature.properties.Unit_Nm;

      // RISK_LAYER_ENABLED: layer may not exist, so guard the query
      const riskProps = RISK_LAYER_ENABLED
        ? (map.queryRenderedFeatures(e.point, { layers: ["padus-risk-blob"] })[0]?.properties || null)
        : null;

      showTooltip(e.originalEvent.clientX, e.originalEvent.clientY,
                  feature.properties, findParentUnit(feature.properties, e.features), riskProps);

      if (!isLargeEnoughToHover(feature)) {
        clearHover();
        setHoveredUnit(null);
        return;
      }

      // Legend row for the hovered agency (DOM only, no map repaint).
      if (agency !== state.hoveredAgency) {
        clearHover();
        state.hoveredAgency = agency;
        state.rowsByName?.[agency]?.classList.add("hovered");
      }
      setHoveredUnit(unit);
    });

    map.on("mouseleave", "padus-fill", () => {
      hideTooltip();
      clearHover();
      setHoveredUnit(null);
    });

    map.on("click", (e) => {
      // Only close the panel if the click hit genuinely empty space —
      // i.e. no hit on any interactive layer (padus-fill, news pins, clusters, etc.)
      // interactiveLayers is extended by news.js after it creates its layers.
      const layersToCheck = RISK_LAYER_ENABLED
        ? [...interactiveLayers, "padus-risk-blob"]
        : interactiveLayers;
      const hits = map.queryRenderedFeatures(e.point, { layers: layersToCheck });
      if (!hits.length) closeInfoPanel();
    });

    map.on("click", "padus-fill", (e) => {
      const zoom = map.getZoom();
      let primaryProps = e.features[0].properties;
      let parentProps = findParentUnit(primaryProps, e.features);

      // At low zoom, Designation sub-parcels are invisible/tiny — promote to parent
      // so the user gets the parent unit's info rather than a confusing sub-parcel.
      if (zoom < 9 && primaryProps.Category === "Designation" && parentProps) {
        primaryProps = parentProps;
        parentProps = null;
      }

      // RISK_LAYER_ENABLED: layer may not exist, so guard the query
      const riskHits = RISK_LAYER_ENABLED
        ? map.queryRenderedFeatures(e.point, { layers: ["padus-risk-blob"] })
        : [];
      let riskProps = riskHits.length ? riskHits[0].properties : null;
      openInfoPanel(primaryProps, parentProps, riskProps);

      // Label stands where you clicked, which is always inside the unit.
      showUnitLabel(e.lngLat, primaryProps.Unit_Nm, primaryProps.Mang_Name);
      flyToUnit(unitBounds(primaryProps.Unit_Nm), { zoomInOnly: true });
    });

    // Click on at-risk blob when the underlying padus-fill is hidden (all agencies unchecked).
    // Query source features directly to bypass the visibility filter and still open the panel.
    // RISK_LAYER_ENABLED: entire handler skipped when flag is false (layer doesn't exist)
    if (RISK_LAYER_ENABLED) map.on("click", "padus-risk-blob", (e) => {
      // If padus-fill already handled this click, don't double-fire
      const fillHits = map.queryRenderedFeatures(e.point, { layers: ["padus-fill"] });
      if (fillHits.length) return;

      const riskProps = e.features[0].properties;
      const unitNm    = riskProps.unit_nm;

      // Query the padus SOURCE (ignoring current filter) to find the matching parcel props
      const sourceFeats = map.querySourceFeatures("padus", {
        sourceLayer: "padus",
        filter: ["==", ["get", "Unit_Nm"], unitNm]
      });
      
      const primaryProps = sourceFeats.length ? { ...sourceFeats[0].properties } : { 
        Unit_Nm: unitNm,
        Mang_Name: riskProps.agency || "BLM",
        State_Nm: riskProps.state_nm || "",
        GIS_Acres: riskProps.gis_acres || 0
      };

      openInfoPanel(primaryProps, null, riskProps);
    });
  });
}
