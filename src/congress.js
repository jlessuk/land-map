/**
 * congress.js
 * Shared threat-type metadata + congress.gov URL helpers.
 * Imported by both risk-list.js and ui.js — no project imports, no circular deps.
 */

// ── Threat type display data ─────────────────────────────────────────────────

export const THREAT_LABELS = {
  'sale-transfer':  'Sale / Transfer',
  'rmp-revision':   'RMP Rollback',
  'extraction':     'Lease / Extraction',
  'administrative': 'Administrative',
};

export const THREAT_COLORS = {
  'sale-transfer':  '#CC3300',
  'rmp-revision':   '#D46600',
  'extraction':     '#D4A843',
  'administrative': '#4A7BA7',
};

// ── State → delegation URL ───────────────────────────────────────────────────

const STATE_ABBR = {
  "Alabama": "AL", "Alaska": "AK", "Arizona": "AZ", "Arkansas": "AR",
  "California": "CA", "Colorado": "CO", "Connecticut": "CT", "Delaware": "DE",
  "Florida": "FL", "Georgia": "GA", "Hawaii": "HI", "Idaho": "ID",
  "Illinois": "IL", "Indiana": "IN", "Iowa": "IA", "Kansas": "KS",
  "Kentucky": "KY", "Louisiana": "LA", "Maine": "ME", "Maryland": "MD",
  "Massachusetts": "MA", "Michigan": "MI", "Minnesota": "MN", "Mississippi": "MS",
  "Missouri": "MO", "Montana": "MT", "Nebraska": "NE", "Nevada": "NV",
  "New Hampshire": "NH", "New Jersey": "NJ", "New Mexico": "NM", "New York": "NY",
  "North Carolina": "NC", "North Dakota": "ND", "Ohio": "OH", "Oklahoma": "OK",
  "Oregon": "OR", "Pennsylvania": "PA", "Rhode Island": "RI", "South Carolina": "SC",
  "South Dakota": "SD", "Tennessee": "TN", "Texas": "TX", "Utah": "UT",
  "Vermont": "VT", "Virginia": "VA", "Washington": "WA", "West Virginia": "WV",
  "Wisconsin": "WI", "Wyoming": "WY", "District of Columbia": "DC",
};

/**
 * Returns a congress.gov URL listing the state's current delegation (119th Congress).
 * @param {string} stateName  Full state name, e.g. "Wyoming"
 * @returns {string|null}
 */
export function stateRepUrl(stateName) {
  if (!stateName) return null;
  const abbr = STATE_ABBR[stateName];
  if (!abbr) return null;
  // Encodes {"congress":"119","state":"WY"} — links directly to filtered member list
  return `https://www.congress.gov/members?q=%7B%22congress%22%3A%22119%22%2C%22state%22%3A%22${abbr}%22%7D&pageSize=10&currentMember=true`;
}

// ── Bill ID → congress.gov web URL ──────────────────────────────────────────

const BILL_TYPE_PATH = {
  'HR':      'house-bill',
  'S':       'senate-bill',
  'HJRES':   'house-joint-resolution',
  'SJRES':   'senate-joint-resolution',
  'HRES':    'house-simple-resolution',
  'SRES':    'senate-simple-resolution',
  'HCONRES': 'house-concurrent-resolution',
  'SCONRES': 'senate-concurrent-resolution',
};

/**
 * Converts a bill_id string ("119-HJRES-130") to a congress.gov web URL.
 * @param {string} billId
 * @returns {string|null}
 */
export function billWebUrl(billId) {
  if (!billId) return null;
  const parts = billId.split('-');
  if (parts.length < 3) return null;
  const [congress, typeRaw, number] = parts;
  const typePath = BILL_TYPE_PATH[typeRaw.toUpperCase()] || typeRaw.toLowerCase();
  return `https://www.congress.gov/bill/${congress}th-congress/${typePath}/${number}`;
}

/**
 * Formats an ISO date string ("2025-12-11") as "Dec 11, 2025".
 * @param {string} dateStr
 * @returns {string}
 */
export function formatActionDate(dateStr) {
  if (!dateStr) return '';
  // Force noon UTC to avoid timezone-boundary shift on date-only strings
  const d = new Date(dateStr + 'T12:00:00Z');
  if (isNaN(d)) return dateStr;
  return d.toLocaleDateString('en-US', { year: 'numeric', month: 'short', day: 'numeric', timeZone: 'UTC' });
}
