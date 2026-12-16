export const DEFAULT_HIDDEN = new Set(["state", "local", "other", "dod", "othf", "usbr"]);
export const hidden = new Set(DEFAULT_HIDDEN);

// ── Feature flag ──────────────────────────────────────────────────────────────
// Set to true to re-enable the legislative at-risk layer and its UI.
// Search "RISK_LAYER_ENABLED" to find every touch point.
// See CLAUDE.md for context on why this is currently off.
export const RISK_LAYER_ENABLED = false;

// false = draw only units that have at least one matched news story (the current product).
// true  = draw every PAD-US unit, as the old full map did (tagged `all-units-v1` in git).
// Search "SHOW_ALL_UNITS" for every touch point.
// Currently true (2026-11-19): news is set aside while the map viewing experience is built out.
export const SHOW_ALL_UNITS = true;

// true  = topo + 3D look: terrain, hillshade, contours, tilt when zoomed in (AWS Terrain Tiles, no key).
// false = flat 2D map without terrain, hillshade or contours.
// Search "TERRAIN_ENABLED" for every touch point.
export const TERRAIN_ENABLED = true;

// true  = USGS National Map satellite imagery (public domain, no key, US only) under roads and labels.
// false = paper-toned topo basemap with hillshade.
// Search "SATELLITE_ENABLED" for every touch point.
export const SATELLITE_ENABLED = true;

export const state = {
  hoveredAgency: null,
  hoveredUnit: null,
  selectedUnit: null,
  parentLineText: "",
  showRiskLayer: RISK_LAYER_ENABLED,

  unitsData: {},
  storiesData: {},
  storiesByUnit: {},
  riskUnits: [],
  newsUnits: [],
  rowsByName: {},   // populated by initLegend()
};

export const RISK_TAGS = new Set(["sale-risk", "budget-cut"]);

export const agencyLabels = {
  "BLM": "Bureau of Land Management", "USFS": "US Forest Service",
  "NPS": "National Park Service", "FWS": "Fish & Wildlife Service",
  "DOD": "Dept. of Defense", "USBR": "Bureau of Reclamation",
  "TRIB": "Tribal", "OTHF": "Other Federal",
  "SLB": "State Land Board", "SFW": "State Fish & Wildlife",
  "SPR": "State Park", "OTHS": "Other State",
  "CITY": "City / Municipality", "CNTY": "County",
  "REG": "Regional Authority", "NGO": "Non-Governmental Org",
  "NRCS": "Natural Resources Conservation Service", "JNT": "Joint Management"
};
