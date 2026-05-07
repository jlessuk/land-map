/**
 * risk-list.js
 * At-Risk Units sidebar panel.
 *
 * Loads at-risk.geojson, renders a sorted+filtered list in #risk-list-panel,
 * and handles click-to-fly + info-panel-open behaviour.
 */

import { openInfoPanel } from './ui.js';
import { updateSelectedFilter } from './map.js';
import { THREAT_LABELS, THREAT_COLORS } from './congress.js';
import { RISK_LAYER_ENABLED } from './state.js';

const LEVEL_COLORS = {
  5: '#990000', 4: '#CC3300', 3: '#D46600', 2: '#D49A33', 1: '#888888',
};

let _features = [];
let _map      = null;
let _filter   = 'all';

// ── Geometry helpers ─────────────────────────────────────────────────────────

/** Walk GeoJSON coordinates recursively to get a [sw, ne] bounding box. */
function geojsonBbox(geom) {
  let minLng = Infinity, minLat = Infinity, maxLng = -Infinity, maxLat = -Infinity;
  function walk(c) {
    if (typeof c[0] === 'number') {
      if (c[0] < minLng) minLng = c[0];
      if (c[0] > maxLng) maxLng = c[0];
      if (c[1] < minLat) minLat = c[1];
      if (c[1] > maxLat) maxLat = c[1];
    } else {
      c.forEach(walk);
    }
  }
  walk(geom.coordinates);
  return [[minLng, minLat], [maxLng, maxLat]];
}

// ── Panel actions ────────────────────────────────────────────────────────────

function flyToFeature(feat) {
  if (!_map) return;
  const bbox = geojsonBbox(feat.geometry);
  _map.fitBounds(bbox, { padding: 80, maxZoom: 11, duration: 800 });
}

function clickUnit(feat) {
  flyToFeature(feat);

  const p = feat.properties;

  // Synthesise PAD-US-style props so openInfoPanel() works unchanged
  const props = {
    Unit_Nm:   p.unit_nm,
    Mang_Name: p.agency,
    GIS_Acres: p.gis_acres,
    State_Nm:  p.state_nm,
    Des_Tp:    null,
  };

  openInfoPanel(props, null, p);
  updateSelectedFilter(p.unit_nm, p.risk_level, p.agency);
}

function closePanel() {
  document.getElementById('risk-list-panel')?.classList.add('closed');
  document.getElementById('risk-list-toggle')?.classList.add('panel-hidden');
}

function openPanel() {
  document.getElementById('risk-list-panel')?.classList.remove('closed');
  document.getElementById('risk-list-toggle')?.classList.remove('panel-hidden');
}

// ── Rendering ────────────────────────────────────────────────────────────────

function renderList() {
  const list = document.getElementById('risk-list-items');
  if (!list) return;

  const visible = _filter === 'all'
    ? _features
    : _features.filter(f => f.properties.threat_type === _filter);

  // Sort highest risk level first
  const sorted = [...visible].sort(
    (a, b) => (Number(b.properties.risk_level) || 0) - (Number(a.properties.risk_level) || 0)
  );

  list.replaceChildren();

  if (sorted.length === 0) {
    const empty = document.createElement('div');
    empty.className = 'risk-list-empty';
    empty.textContent = 'No units match this filter.';
    list.appendChild(empty);
    return;
  }

  let lastLevel = null;

  for (const feat of sorted) {
    const p     = feat.properties;
    const level = Number(p.risk_level) || 1;

    // ── Level group header ──
    if (level !== lastLevel) {
      const hdr = document.createElement('div');
      hdr.className = 'risk-list-level-header';

      const dot = document.createElement('span');
      dot.className = 'risk-dot';
      dot.style.background = LEVEL_COLORS[level] || '#888';
      hdr.appendChild(dot);

      const lbl = document.createElement('span');
      lbl.textContent = `Level ${level}  —  ${p.risk_label || ''}`;
      hdr.appendChild(lbl);

      list.appendChild(hdr);
      lastLevel = level;
    }

    // ── Unit row ──
    const row = document.createElement('button');
    row.className = 'risk-list-row';
    row.type = 'button';

    const name = document.createElement('div');
    name.className = 'risk-list-name';
    name.textContent = p.unit_nm;
    row.appendChild(name);

    const meta = document.createElement('div');
    meta.className = 'risk-list-meta';
    meta.textContent = [p.agency, p.state_nm].filter(Boolean).join(' · ');

    if (p.threat_type && THREAT_LABELS[p.threat_type]) {
      const badge = document.createElement('span');
      badge.className = 'threat-badge threat-badge--xs';
      const col = THREAT_COLORS[p.threat_type] || '#888';
      badge.style.cssText = `background:${col}18;color:${col};border-color:${col}44;margin-left:4px;`;
      badge.textContent = THREAT_LABELS[p.threat_type];
      meta.appendChild(document.createTextNode(' '));
      meta.appendChild(badge);
    }

    row.appendChild(meta);
    row.addEventListener('click', () => clickUnit(feat));
    list.appendChild(row);
  }
}

// ── Init ─────────────────────────────────────────────────────────────────────

export async function initRiskList(mapInstance) {
  // RISK_LAYER_ENABLED: bail out early — panel + toggle stay hidden, no fetch
  if (!RISK_LAYER_ENABLED) {
    document.getElementById('risk-list-panel')?.classList.add('closed');
    return;
  }

  // Panel starts closed in HTML — open it now that we know the flag is on
  document.getElementById('risk-list-panel')?.classList.remove('closed');

  _map = mapInstance;

  try {
    const resp = await fetch('/data/at-risk.geojson');
    const gj   = await resp.json();
    _features  = gj.features || [];
  } catch (e) {
    console.warn('risk-list: could not load at-risk.geojson', e);
    _features = [];
  }

  // Update toggle button label with live count
  const n         = _features.length;
  const toggleBtn = document.getElementById('risk-list-toggle');
  const labelSpan = document.getElementById('risk-list-toggle-label');
  if (labelSpan) {
    labelSpan.textContent = `${n} unit${n !== 1 ? 's' : ''} at risk`;
  }
  const countSpan = document.getElementById('risk-list-count');
  if (countSpan) {
    countSpan.textContent = `${n} Unit${n !== 1 ? 's' : ''} At Risk`;
  }

  // Wire filter dropdown
  document.getElementById('risk-list-filter')?.addEventListener('change', e => {
    _filter = e.target.value;
    renderList();
  });

  // Wire close button
  document.getElementById('risk-list-close')?.addEventListener('click', closePanel);

  // Toggle button reopens the panel
  toggleBtn?.addEventListener('click', openPanel);

  renderList();
}
