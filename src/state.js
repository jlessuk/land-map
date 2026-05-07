export const DEFAULT_HIDDEN = new Set(["state", "local", "other", "dod", "othf", "usbr"]);
export const hidden = new Set(DEFAULT_HIDDEN);

export const state = {
  hoveredAgency: null,
  hoveredUnit: null,
  parentLineText: "",
  showRiskLayer: true,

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
