import maplibregl from 'maplibre-gl';
import * as pmtiles from 'pmtiles';
import { state, hidden } from './state.js';
import { GROUPS, findParentUnit } from './data.js';
import { showTooltip, hideTooltip, openInfoPanel, closeInfoPanel } from './ui.js';

let map;
let hoverTimer = null;

// Returns true if the feature is large enough on-screen to be worth hovering.
function isLargeEnoughToHover(feature) {
  const acres = parseFloat(feature.properties.GIS_Acres);
  if (!acres || isNaN(acres)) return false;
  const minAcres = 50 * Math.pow(2, Math.max(0, 12 - map.getZoom()) * 1.5);
  return acres >= minAcres;
}

export function buildVisibilityFilter() {
  const filters = [];
  if (hidden.size > 0) {
    const hiddenNames = [];
    for (const g of GROUPS) {
      if (g && hidden.has(g.id)) hiddenNames.push(...g.names);
    }
    filters.push(["!", ["in", ["get", "Mang_Name"], ["literal", hiddenNames]]]);
  }
  if (state.atRiskOnly && state.riskUnits.length > 0) {
    filters.push(["in", ["get", "Unit_Nm"], ["literal", state.riskUnits]]);
  }
  if (filters.length === 0) return null;
  if (filters.length === 1) return filters[0];
  return ["all", ...filters];
}

function buildOpacityExpr() {
  if (!state.hoveredAgency) return 0.6;
  return [
    "case",
    ["==", ["get", "Mang_Name"], state.hoveredAgency], 0.85,
    0.12
  ];
}

function buildOutlineOpacityExpr() {
  if (!state.hoveredAgency) return 0.3;
  return [
    "case",
    ["==", ["get", "Mang_Name"], state.hoveredAgency], 0.7,
    0.05
  ];
}

export function applyVisibility() {
  if (!map || !map.getLayer("padus-fill")) return;
  const f = buildVisibilityFilter();
  map.setFilter("padus-fill", f);
  map.setFilter("padus-outline", f);
}

export function applyHover() {
  if (!map || !map.getLayer("padus-fill")) return;
  map.setPaintProperty("padus-fill", "fill-opacity", buildOpacityExpr());
  map.setPaintProperty("padus-outline", "line-opacity", buildOutlineOpacityExpr());
}

export function updateSelectedFilter(unitName) {
  if (!map || !map.getLayer("padus-fws-selected")) return;
  map.setFilter("padus-fws-selected", ["==", ["get", "Unit_Nm"], unitName || ""]);
}

function clearHover() {
  if (!state.hoveredAgency) return;
  if (state.rowsByName && state.rowsByName[state.hoveredAgency]) {
    state.rowsByName[state.hoveredAgency].classList.remove("hovered");
  }
  state.hoveredAgency = null;
  applyHover();
  map.getCanvas().style.cursor = "";
}

export function initMap() {
  const protocol = new pmtiles.Protocol();
  maplibregl.addProtocol("pmtiles", protocol.tile);

  map = new maplibregl.Map({
    container: "map",
    style: "https://tiles.openfreemap.org/styles/liberty",
    center: [-107.5, 43],
    zoom: 6
  });

  map.on("load", () => {
    map.addSource("padus", {
      type: "vector",
      url: "pmtiles://https://pub-bdc2c7b1ac9a4433b370860680b9321f.r2.dev/pad-us-wy.pmtiles"
    });

    map.addLayer({
      id: "padus-fill",
      type: "fill",
      source: "padus",
      "source-layer": "padus",
      paint: {
        "fill-color": [
          "match", ["get", "Mang_Name"],
          "BLM",  "#D4A843",
          "USFS", "#8DB33A",
          "NPS",  "#2D5A27",
          "FWS",  "#4A9B8E",
          "DOD",  "#777777",
          "USBR", "#4A7BA7",
          "OTHF", "#A07840",
          "SLB",  "#5B8DB8",
          "SFW",  "#6B9EC8",
          "SPR",  "#4A7BA7",
          "OTHS", "#5070A0",
          "TRIB", "#C4956A",
          "CITY", "#8A8A60",
          "CNTY", "#8A8A60",
          "REG",  "#8A8A60",
          "NGO",  "#9B7BA7",
          "NRCS", "#A0B870",
          "JNT",  "#B09060",
          "#CCCCCC"
        ],
        "fill-opacity": 1
      }
    });

    map.addLayer({
      id: "padus-outline",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      paint: {
        "line-color": "#00000040",
        "line-width": ["interpolate", ["linear"], ["zoom"], 9, 0, 12, 0.5],
        "line-opacity": 0.3
      }
    });

    const darkAgencyExpr = [
      "match", ["get", "Mang_Name"],
      "BLM",  "#7A5010", "USFS", "#3A5510", "NPS",  "#162B12",
      "FWS",  "#1A4A40", "USBR", "#1E3D57", "DOD",  "#3A3A3A",
      "OTHF", "#503C20", "SLB",  "#2D4A6B", "SFW",  "#2D4A6B",
      "SPR",  "#2D4A6B", "TRIB", "#6B4A2D", "#3A3A3A"
    ];

    map.addLayer({
      id: "padus-story-risk-casing",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      filter: ["in", ["get", "Unit_Nm"], ["literal", []]],
      paint: { "line-color": "#FFB090", "line-width": 5, "line-opacity": 0.75 }
    });

    map.addLayer({
      id: "padus-story-risk",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      filter: ["in", ["get", "Unit_Nm"], ["literal", []]],
      paint: { "line-color": darkAgencyExpr, "line-width": 2.5, "line-dasharray": [3, 2], "line-opacity": 0.92 }
    });

    map.addLayer({
      id: "padus-story-news-casing",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      filter: ["in", ["get", "Unit_Nm"], ["literal", []]],
      paint: { "line-color": "#FFF0A0", "line-width": 4.5, "line-opacity": 0.72 }
    });

    map.addLayer({
      id: "padus-story-news",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      filter: ["in", ["get", "Unit_Nm"], ["literal", []]],
      paint: { "line-color": darkAgencyExpr, "line-width": 2, "line-dasharray": [3, 2], "line-opacity": 0.88 }
    });

    map.addLayer({
      id: "padus-fws-hover",
      type: "line",
      source: "padus",
      "source-layer": "padus",
      filter: ["==", ["get", "Unit_Nm"], ""],
      paint: { "line-color": "#ffffff", "line-width": 2, "line-opacity": 0.9 }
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

    // Size threshold for risk/news borders
    const sizeExpr = [">=", ["to-number", ["get", "GIS_Acres"]], ["step", ["zoom"], 10000, 8, 2000, 10, 300, 12, 50]];
    const riskFilter = ["all", ["in", ["get", "Unit_Nm"], ["literal", state.riskUnits]], sizeExpr];
    const newsFilter = ["all", ["in", ["get", "Unit_Nm"], ["literal", state.newsUnits]], sizeExpr];
    
    map.setFilter("padus-story-risk-casing", riskFilter);
    map.setFilter("padus-story-risk", riskFilter);
    map.setFilter("padus-story-news-casing", newsFilter);
    map.setFilter("padus-story-news", newsFilter);

    // Hover interactions
    map.on("mousemove", "padus-fill", (e) => {
      const feature = e.features[0];
      const agency  = feature.properties.Mang_Name;
      const unit    = feature.properties.Unit_Nm;

      showTooltip(e.originalEvent.clientX, e.originalEvent.clientY,
                  feature.properties, findParentUnit(feature.properties, e.features));

      clearTimeout(hoverTimer);

      if (!isLargeEnoughToHover(feature)) {
        clearHover();
        if (state.hoveredUnit) {
          state.hoveredUnit = null;
          map.setFilter("padus-fws-hover", ["==", ["get", "Unit_Nm"], ""]);
          map.getCanvas().style.cursor = "";
        }
        return;
      }

      if (agency === state.hoveredAgency && unit === state.hoveredUnit) return;

      hoverTimer = setTimeout(() => {
        if (state.hoveredAgency && state.rowsByName && state.rowsByName[state.hoveredAgency]) {
          state.rowsByName[state.hoveredAgency].classList.remove("hovered");
        }
        state.hoveredAgency = agency;
        applyHover();
        if (state.rowsByName && state.rowsByName[agency]) {
          state.rowsByName[agency].classList.add("hovered");
        }

        state.hoveredUnit = unit;
        map.setFilter("padus-fws-hover", ["==", ["get", "Unit_Nm"], state.hoveredUnit]);
        map.getCanvas().style.cursor = "pointer";
      }, 150);
    });

    map.on("mouseleave", "padus-fill", () => {
      hideTooltip();
      clearTimeout(hoverTimer);
      clearHover();
      if (state.hoveredUnit) {
        state.hoveredUnit = null;
        map.setFilter("padus-fws-hover", ["==", ["get", "Unit_Nm"], ""]);
      }
      map.getCanvas().style.cursor = "";
    });

    map.on("click", (e) => {
      const hits = map.queryRenderedFeatures(e.point, { layers: ["padus-fill"] });
      if (!hits.length) closeInfoPanel();
    });

    map.on("click", "padus-fill", (e) => {
      let primaryProps = e.features[0].properties;
      let parentProps = findParentUnit(primaryProps, e.features);
      openInfoPanel(primaryProps, parentProps);
    });
  });
}
