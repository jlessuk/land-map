import { state, RISK_TAGS } from './state.js';
import { WORKER_URL } from './config.js';

export const GROUPS = [
  { id: "blm",    label: "BLM",                 color: "#D4A843", names: ["BLM"] },
  { id: "usfs",   label: "US Forest Service",    color: "#8DB33A", names: ["USFS"] },
  { id: "nps",    label: "National Park Service", color: "#2D5A27", names: ["NPS"] },
  { id: "fws",    label: "Fish & Wildlife",       color: "#4A9B8E", names: ["FWS"] },
  { id: "tribal", label: "Tribal",                color: "#C4956A", names: ["TRIB", "BIA"] },
  null,
  { id: "usbr",   label: "Bureau of Reclamation", color: "#4A7BA7", names: ["USBR", "BOR"] },
  { id: "dod",    label: "Dept. of Defense",      color: "#777777", names: ["DOD", "USACE", "DOE"] },
  { id: "othf",   label: "Other Federal",         color: "#A07840", names: ["OTHF", "NOAA", "GSA", "NASA", "TVA", "ARC"] },
  { id: "state",  label: "State Agencies",        color: "#5B8DB8", names: ["SLB", "SFW", "SPR", "OTHS", "SDE", "SDN", "ST", "SWR"] },
  { id: "local",  label: "Local Government",      color: "#8A8A60", names: ["CITY", "CNTY", "REG", "LOC"] },
  { id: "other",  label: "Other / NGO / Joint",   color: "#CCCCCC", names: ["NGO", "NRCS", "JNT", "UNK", "PVT", "PU"] },
];

export const DES_TP_LABELS = {
  "WA":    "Wilderness Area", "WSA":   "Wilderness Study Area", "IRA":   "Inventoried Roadless Area",
  "NRA":   "National Recreation Area", "WSR":   "Wild and Scenic River", "RNA":   "Research Natural Area",
  "ACEC":  "Area of Critical Environmental Concern", "SRMA":  "Special Recreation Management Area",
  "NM":    "National Monument", "NP":    "National Park", "NPS":   "National Preserve",
  "NHS":   "National Historic Site", "NHP":   "National Historical Park", "NWR":   "National Wildlife Refuge",
  "NG":    "National Grassland", "MIL":   "Military Reservation", "HCA":   "Habitat Conservation Area",
  "OHWM":  "Ordinary High Water Mark", "SWA":   "State Wildlife Area", "SP":    "State Park",
  "SF":    "State Forest", "SB":    "State Beach", "TRIBL": "Tribal Land", "OTH":   "Other Designation",
};

export function formatDesType(desTp) {
  if (!desTp) return null;
  return DES_TP_LABELS[desTp] || desTp;
}

export function findParentUnit(primaryProps, pool) {
  if (!pool || !primaryProps) return null;
  if (primaryProps.Category !== "Designation") return null;
  for (const f of pool) {
    const cat = f.properties.Category;
    if ((cat === "Fee" || cat === "Proclamation") && f.properties.Unit_Nm !== primaryProps.Unit_Nm) {
      return f.properties;
    }
  }
  return null;
}

export const agencyColors = {};
for (const g of GROUPS) {
  if (g) for (const name of g.names) agencyColors[name] = g.color;
}

export function getAgencyLabel(code) {
  for (const g of GROUPS) {
    if (g && g.names.includes(code)) return g.label;
  }
  return code;
}

export const STORIES_API = `${WORKER_URL}/stories`;

export async function loadData() {
  try {
    const [units, stories] = await Promise.all([
      fetch("/data/units-wy.json").then(r => r.json()),
      fetch(STORIES_API).then(r => r.json()),
    ]);

    state.unitsData = units;
    state.storiesData = {};
    state.storiesByUnit = {};

    for (const s of stories) {
      s.tags   = s.tags   ? JSON.parse(s.tags)   : [];
      s.bounds = s.bounds ? JSON.parse(s.bounds) : null;
      state.storiesData[s.id] = s;
      (state.storiesByUnit[s.unit_name] ??= []).push(s.id);
    }

    for (const [unitName, ids] of Object.entries(state.storiesByUnit)) {
      const isRisk = ids.some(id => state.storiesData[id].tags.some(t => RISK_TAGS.has(t)));
      (isRisk ? state.riskUnits : state.newsUnits).push(unitName);
    }
    return true;
  } catch (err) {
    console.error("Failed to load data", err);
    return false;
  }
}
