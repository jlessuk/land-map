/**
 * app.js
 * Map page entry point: loads unit descriptions and approved stories, then
 * starts the legend and info panel, news panel, map and search.
 */

import "maplibre-gl/dist/maplibre-gl.css";
import "./style.css";

import { loadData } from "./data.js";
import { initUI } from "./ui.js";
import { initMap, getMap } from "./map.js";
import { initRiskList } from "./risk-list.js";
import { initNewsPanel } from "./news-panel.js";
import { initSearch } from "./search.js";

// initNewsLayer() (src/news.js, DORMANT) is intentionally not called: stories
// already show in the news and info panels, and in the endangered-only view
// (SHOW_ALL_UNITS = false) the drawn units themselves mark them.
async function bootstrap() {
  await loadData();
  initUI();
  initNewsPanel();
  initMap();
  getMap().on("load", () => {
    initRiskList(getMap());
  });
  initSearch();
}

bootstrap();
