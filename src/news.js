/**
 * news.js
 * News story pins on the map.
 *
 * Loads stories.geojson (one Point per land unit), renders clustered circles
 * and individual pins, and wires click → info panel.
 *
 * The info panel already renders story cards via state.storiesByUnit /
 * state.storiesData — we just call openInfoPanel() with the right unit name.
 */

import { openInfoPanel } from "./ui.js";
import { updateSelectedFilter, interactiveLayers } from "./map.js";

// News pin color — warm orange, distinct from agency fills and risk borders
const PIN_COLOR     = "#E8640A";
const CLUSTER_STEPS = ["#F0943A", 5, "#E06420", 20, "#C03800"];

export async function initNewsLayer(mapInstance) {
  let geojson;
  try {
    const resp = await fetch("/data/stories.geojson");
    geojson = await resp.json();
  } catch (e) {
    console.warn("news: could not load stories.geojson", e);
    return;
  }

  if (!geojson.features || geojson.features.length === 0) {
    console.info("news: no story pins to render");
    return;
  }

  mapInstance.addSource("news-stories", {
    type: "geojson",
    data: geojson,
    cluster: true,
    clusterMaxZoom: 9,
    clusterRadius: 50,
    clusterProperties: {
      // carry the max story_count through so clusters can show total
      max_count: ["max", ["get", "story_count"]],
    },
  });

  // Cluster circles — sized and colored by article count
  mapInstance.addLayer({
    id: "news-clusters",
    type: "circle",
    source: "news-stories",
    filter: ["has", "point_count"],
    paint: {
      "circle-color": ["step", ["get", "point_count"], ...CLUSTER_STEPS],
      "circle-radius": ["step", ["get", "point_count"], 18, 5, 24, 20, 30],
      "circle-opacity": 0.92,
      "circle-stroke-width": 2.5,
      "circle-stroke-color": "#ffffff",
    },
  });

  // Article count label inside each cluster
  mapInstance.addLayer({
    id: "news-cluster-count",
    type: "symbol",
    source: "news-stories",
    filter: ["has", "point_count"],
    layout: {
      "text-field": "{point_count_abbreviated}",
      "text-font": ["Open Sans Bold", "Arial Unicode MS Bold"],
      "text-size": 12,
    },
    paint: { "text-color": "#ffffff" },
  });

  // Individual pins (unclustered) — color fades from orange → gold → gray by age
  mapInstance.addLayer({
    id: "news-pin",
    type: "circle",
    source: "news-stories",
    filter: ["!", ["has", "point_count"]],
    paint: {
      "circle-color": [
        "step", ["get", "days_old"],
        "#E8640A",       // 0–6 days: bright orange
        7,  "#C89030",   // 7–29 days: warm gold
        30, "#999999"    // 30+ days: muted gray
      ],
      "circle-radius": 9,
      "circle-opacity": 0.92,
      "circle-stroke-width": 2.5,
      "circle-stroke-color": "#ffffff",
    },
  });

  // Story-count label on individual pins with 2+ stories
  mapInstance.addLayer({
    id: "news-pin-count",
    type: "symbol",
    source: "news-stories",
    filter: ["all", ["!", ["has", "point_count"]], [">=", ["get", "story_count"], 2]],
    layout: {
      "text-field": "{story_count}",
      "text-font": ["Open Sans Bold", "Arial Unicode MS Bold"],
      "text-size": 10,
    },
    paint: { "text-color": "#ffffff" },
  });

  // Register layers with the global close-on-empty check in map.js
  interactiveLayers.push("news-pin", "news-clusters");

  // Click cluster → zoom to expand it
  mapInstance.on("click", "news-clusters", (e) => {
    const feature   = e.features[0];
    const clusterId = feature.properties.cluster_id;
    mapInstance.getSource("news-stories").getClusterExpansionZoom(clusterId, (err, zoom) => {
      if (err) return;
      mapInstance.easeTo({ center: feature.geometry.coordinates, zoom: zoom + 0.5 });
    });
  });

  // Click individual pin → fly to unit and open info panel
  mapInstance.on("click", "news-pin", (e) => {
    const p = e.features[0].properties;

    // Synthesise PAD-US-style props so openInfoPanel() works unchanged
    const props = {
      Unit_Nm:   p.unit_name,
      Mang_Name: p.agency  || "BLM",
      GIS_Acres: p.total_acres || null,
      State_Nm:  p.state_nm || null,
      Des_Tp:    null,
    };

    openInfoPanel(props, null, null);
    updateSelectedFilter(p.unit_name, null, p.agency || "BLM");
  });

  // Pointer cursor
  for (const layer of ["news-pin", "news-clusters"]) {
    mapInstance.on("mouseenter", layer, () => {
      mapInstance.getCanvas().style.cursor = "pointer";
    });
    mapInstance.on("mouseleave", layer, () => {
      mapInstance.getCanvas().style.cursor = "";
    });
  }
}
