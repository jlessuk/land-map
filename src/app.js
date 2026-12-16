import "maplibre-gl/dist/maplibre-gl.css";
import "./style.css";

import { loadData } from "./data.js";
import { initUI } from "./ui.js";
import { initMap, getMap } from "./map.js";
import { initRiskList } from "./risk-list.js";
import { initNewsPanel } from "./news-panel.js";
import { initSearch } from "./search.js";

// Land plots are filtered to news-covered units (see buildVisibilityFilter in
// map.js; SHOW_ALL_UNITS in state.js turns that off), so the news pin/cluster
// layer on top of them is redundant. initNewsLayer() is intentionally not called here.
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
