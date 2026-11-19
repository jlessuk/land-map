/**
 * search.js
 * Top-center land unit search bar.
 * Loads search-index.json (federal units only, ~788KB), does live substring
 * matching as the user types, shows a dropdown of up to 8 results.
 * Clicking a result calls flyToUnit() to pan/zoom the map.
 */

import { flyToUnit } from "./map.js";

let searchData = null;
let activeIdx  = -1;

export async function initSearch() {
  const container = document.getElementById("search-container");
  const input     = document.getElementById("search-input");
  const results   = document.getElementById("search-results");
  if (!container || !input || !results) return;

  try {
    const resp = await fetch("/data/search-index.json");
    searchData = await resp.json();
  } catch (e) {
    console.warn("search: could not load search-index.json", e);
    input.disabled = true;
    input.placeholder = "Search unavailable";
    return;
  }

  input.addEventListener("input", () => {
    const q = input.value.trim().toLowerCase();
    if (q.length < 2) { hide(results); return; }
    const matches = searchData.filter(e => e.n.toLowerCase().includes(q)).slice(0, 8);
    render(results, input, matches);
  });

  input.addEventListener("keydown", (e) => {
    const items = results.querySelectorAll(".search-result-item");
    if (!items.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      activeIdx = Math.min(activeIdx + 1, items.length - 1);
      syncActive(items);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      activeIdx = Math.max(activeIdx - 1, 0);
      syncActive(items);
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (activeIdx >= 0) items[activeIdx]?.click();
      else if (items.length === 1) items[0].click();
    } else if (e.key === "Escape") {
      hide(results);
      input.blur();
    }
  });

  // Close dropdown when clicking outside
  document.addEventListener("click", (e) => {
    if (!container.contains(e.target)) hide(results);
  });
}

function render(results, input, matches) {
  results.replaceChildren();
  if (!matches.length) { hide(results); return; }

  activeIdx = -1;
  for (const entry of matches) {
    const item = document.createElement("div");
    item.className = "search-result-item";

    const name = document.createElement("div");
    name.className = "search-result-name";
    name.textContent = entry.n;

    const agency = document.createElement("span");
    agency.className = "search-result-agency";
    agency.textContent = entry.a;

    item.appendChild(name);
    item.appendChild(agency);

    item.addEventListener("click", () => {
      input.value = entry.n;
      hide(results);
      flyToUnit(entry.b, { label: { name: entry.n, agency: entry.a } });
    });

    results.appendChild(item);
  }
  results.style.display = "block";
}

function hide(results) {
  results.style.display = "none";
  activeIdx = -1;
}

function syncActive(items) {
  items.forEach((el, i) => el.classList.toggle("active", i === activeIdx));
  if (activeIdx >= 0) items[activeIdx]?.scrollIntoView({ block: "nearest" });
}
