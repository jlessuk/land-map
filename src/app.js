import 'maplibre-gl/dist/maplibre-gl.css';
import './style.css';

import { loadData } from './data.js';
import { initUI } from './ui.js';
import { initMap } from './map.js';

async function bootstrap() {
  await loadData();
  initUI();
  initMap();
}

bootstrap();
