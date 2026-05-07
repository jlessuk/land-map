import 'maplibre-gl/dist/maplibre-gl.css';
import './style.css';

import { loadData } from './data.js';
import { initUI } from './ui.js';
import { initMap, getMap } from './map.js';
import { initRiskList } from './risk-list.js';

async function bootstrap() {
  await loadData();
  initUI();
  initMap();
  // initRiskList runs after the map 'load' event so fitBounds is available
  getMap().on('load', () => initRiskList(getMap()));
}

bootstrap();
