import "maplibre-gl/dist/maplibre-gl.css";
import "./style.css";

import { loadData } from "./data.js";
import { initUI } from "./ui.js";
import { initMap, getMap } from "./map.js";
import { initRiskList } from "./risk-list.js";
import { initNewsLayer } from "./news.js";
import { initNewsPanel } from "./news-panel.js";
import { initSearch } from "./search.js";

async function bootstrap() {
  await loadData();
  initUI();
  initNewsPanel();
  initMap();
  getMap().on("load", () => {
    initRiskList(getMap());
    initNewsLayer(getMap());
  });
  initSearch();
}

bootstrap();
