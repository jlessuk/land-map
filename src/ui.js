import { state, hidden, DEFAULT_HIDDEN, RISK_TAGS, agencyLabels } from './state.js';
import { GROUPS, formatDesType, getAgencyLabel, agencyColors } from './data.js';
import { applyVisibility, updateSelectedFilter } from './map.js';

let checkboxes = [];

export function initLegend() {
  const legend = document.getElementById("legend");

  for (const group of GROUPS) {
    if (!group) {
      const hr = document.createElement("hr");
      hr.className = "legend-divider";
      legend.appendChild(hr);
      continue;
    }

    const row = document.createElement("label");
    row.className = "legend-row";
    row.dataset.agency = group.names.join(",");

    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = !DEFAULT_HIDDEN.has(group.id);
    cb.dataset.groupId = group.id;

    const swatch = document.createElement("div");
    swatch.className = "swatch";
    swatch.style.background = group.color;

    const span = document.createElement("span");
    span.textContent = group.label;

    row.appendChild(cb);
    row.appendChild(swatch);
    row.appendChild(span);
    legend.appendChild(row);
    checkboxes.push({ cb, group, row });

    cb.addEventListener("change", () => {
      if (cb.checked) hidden.delete(group.id);
      else hidden.add(group.id);
      applyVisibility();
      updateToggleAllLabel();
    });
  }

  // --- Toggle All ---
  const toggleCb = document.getElementById("toggle-all");
  toggleCb.addEventListener("change", () => {
    const selectAll = toggleCb.checked;
    for (const { cb, group } of checkboxes) {
      cb.checked = selectAll;
      if (selectAll) hidden.delete(group.id);
      else hidden.add(group.id);
    }
    applyVisibility();
  });

  const legendDivider2 = document.createElement("hr");
  legendDivider2.className = "legend-divider";
  legend.appendChild(legendDivider2);

  const storyHeading = document.createElement("div");
  storyHeading.className = "legend-story-heading";
  storyHeading.textContent = "Stories";
  legend.appendChild(storyHeading);

  const riskRow = document.createElement("label");
  riskRow.className = "legend-story-row";
  riskRow.style.paddingLeft = "0";
  riskRow.style.cursor = "pointer";

  const atRiskCb = document.createElement("input");
  atRiskCb.type = "checkbox";
  atRiskCb.style.cssText = "width:13px;height:13px;flex-shrink:0;cursor:pointer;accent-color:#8B3010;";

  const riskDash = document.createElement("div");
  riskDash.className = "legend-story-dash";
  riskDash.style.background = "repeating-linear-gradient(to right,#7A3020 0px,#7A3020 4px,#FFB090 4px,#FFB090 7px)";

  const riskSpan = document.createElement("span");
  riskSpan.textContent = "At-risk legislation";

  riskRow.appendChild(atRiskCb);
  riskRow.appendChild(riskDash);
  riskRow.appendChild(riskSpan);
  legend.appendChild(riskRow);

  atRiskCb.addEventListener("change", () => {
    state.atRiskOnly = atRiskCb.checked;
    applyVisibility();
  });

  const newsRow = document.createElement("div");
  newsRow.className = "legend-story-row";
  const newsDash = document.createElement("div");
  newsDash.className = "legend-story-dash";
  newsDash.style.background = "repeating-linear-gradient(to right,#2A3A60 0px,#2A3A60 4px,#FFF0A0 4px,#FFF0A0 7px)";
  const newsSpan = document.createElement("span");
  newsSpan.textContent = "In the news";

  newsRow.appendChild(newsDash);
  newsRow.appendChild(newsSpan);
  legend.appendChild(newsRow);

  const rowsByName = {};
  for (const { group, row } of checkboxes) {
    for (const name of group.names) rowsByName[name] = row;
  }
  state.rowsByName = rowsByName;
  
  updateToggleAllLabel();
}

function updateToggleAllLabel() {
  const toggleCb = document.getElementById("toggle-all");
  const allHidden = hidden.size === checkboxes.length;
  const noneHidden = hidden.size === 0;
  toggleCb.checked = noneHidden;
  toggleCb.indeterminate = !noneHidden && !allHidden;
}

export function showTooltip(x, y, topProps, parentProps) {
  const tooltip = document.getElementById("tooltip");
  const unitName   = topProps.Unit_Nm;
  const agencyCode = topProps.Mang_Name;
  const desLabel   = formatDesType(topProps.Des_Tp);
  let html = `<strong>${unitName || "Unknown Unit"}</strong>`;
  if (parentProps) {
    const prefix = desLabel ? desLabel + " within" : "within";
    state.parentLineText = prefix + " " + parentProps.Unit_Nm;
    html += `<span class="tip-parent">${state.parentLineText}</span>`;
  } else {
    state.parentLineText = "";
  }
  html += `<span class="tip-agency">${getAgencyLabel(agencyCode)}</span>`;
  
  tooltip.innerHTML = html;
  tooltip.style.display = "block";
  const tw = tooltip.offsetWidth;
  const th = tooltip.offsetHeight;
  const left = (x + 16 + tw > window.innerWidth)  ? x - tw - 8 : x + 16;
  const top  = (y + 10 + th > window.innerHeight) ? y - th - 4 : y + 10;
  tooltip.style.left = left + "px";
  tooltip.style.top  = top  + "px";
}

export function hideTooltip() {
  document.getElementById("tooltip").style.display = "none";
}

export function openInfoPanel(props, parentProps) {
  const infoPanel = document.getElementById("info-panel");
  const infoPanelTitle = document.getElementById("info-panel-title");
  const infoPanelMeta = document.getElementById("info-panel-meta");
  const infoPanelSummary = document.getElementById("info-panel-summary");
  const infoPanelLinks = document.getElementById("info-panel-links");
  const infoPanelAgency  = document.getElementById("info-panel-agency");
  const infoPanelStatic  = document.getElementById("info-panel-static");
  const infoPanelDivider = document.getElementById("info-panel-divider");
  const infoPanelNews    = document.getElementById("info-panel-news");
  const infoPanelCards   = document.getElementById("info-panel-story-cards");
  const infoPanelParent = document.getElementById("info-panel-parent");

  const unitName  = props.Unit_Nm;
  let entry     = state.unitsData[unitName];
  let storyIds  = state.storiesByUnit[unitName] || [];
  let usingParentData = false;
  let parentName = null;

  if (!entry && storyIds.length === 0 && parentProps) {
    parentName = parentProps.Unit_Nm;
    if (state.unitsData[parentName] || state.storiesByUnit[parentName]) {
      entry = state.unitsData[parentName];
      storyIds = state.storiesByUnit[parentName] || [];
      usingParentData = true;
    }
  }

  const stories   = storyIds.map(id => state.storiesData[id]).filter(Boolean);
  const acres     = props.GIS_Acres ? Math.round(props.GIS_Acres).toLocaleString() : "unknown";
  const agencyColor = agencyColors[props.Mang_Name] || "#888";

  document.getElementById("info-panel-header").style.borderTopColor = agencyColor;
  infoPanelTitle.textContent  = unitName;

  let localParentText = "";
  if (parentProps) {
    const desLabel = formatDesType(props.Des_Tp);
    const prefix = desLabel ? desLabel + " within" : "within";
    localParentText = prefix + " " + parentProps.Unit_Nm;
  }

  if (localParentText) {
    infoPanelParent.textContent = localParentText;
    infoPanelParent.style.display = "block";
  } else {
    infoPanelParent.style.display = "none";
  }

  infoPanelAgency.textContent = agencyLabels[props.Mang_Name] || props.Mang_Name;
  infoPanelAgency.style.color = agencyColor;
  infoPanelAgency.style.background = agencyColor + "22";
  infoPanelAgency.style.borderColor = agencyColor + "55";
  infoPanelMeta.textContent   = acres + " acres · " + props.State_Nm;

  const emptyEl = document.getElementById("info-panel-empty");
  emptyEl.style.display = (!entry && !stories.length) ? "" : "none";
  
  const noticeEl = document.getElementById("info-panel-parent-notice");
  if (usingParentData) {
    noticeEl.innerHTML = `<strong>Note:</strong> Showing information for the ${localParentText}.`;
    noticeEl.style.display = "";
  } else {
    noticeEl.style.display = "none";
  }

  if (entry) {
    infoPanelSummary.textContent = entry.summary;
    infoPanelLinks.innerHTML = "";
    for (const link of entry.links) {
      const li = document.createElement("li");
      const a  = document.createElement("a");
      a.href = link.url;
      a.textContent = link.label;
      a.target = "_blank";
      a.rel = "noopener noreferrer";
      li.appendChild(a);
      infoPanelLinks.appendChild(li);
    }
    infoPanelStatic.style.display = "";
  } else {
    infoPanelStatic.style.display = "none";
  }

  if (stories.length) {
    infoPanelCards.innerHTML = "";
    for (const story of stories) {
      const card = document.createElement("div");
      const isRisk = (story.tags || []).some(t => RISK_TAGS.has(t));
      card.className = "story-card" + (isRisk ? " is-risk" : "");

      const a = document.createElement("a");
      a.className = "story-headline";
      a.href = story.url;
      a.textContent = story.headline;
      a.target = "_blank";
      a.rel = "noopener noreferrer";

      const meta = document.createElement("div");
      meta.className = "story-meta";
      meta.textContent = story.source + " · " + story.date;

      const tags = document.createElement("div");
      tags.className = "story-tags";
      for (const tag of (story.tags || [])) {
        const pill = document.createElement("span");
        pill.className = "story-tag " + tag;
        pill.textContent = tag.replace(/-/g, " ");
        tags.appendChild(pill);
      }

      card.appendChild(a);
      card.appendChild(meta);
      card.appendChild(tags);
      infoPanelCards.appendChild(card);
    }
    infoPanelNews.style.display    = "";
    infoPanelDivider.style.display = entry ? "" : "none";
  } else {
    infoPanelNews.style.display    = "none";
    infoPanelDivider.style.display = "none";
  }

  updateSelectedFilter(unitName);
  infoPanel.classList.add("open");
}

export function closeInfoPanel() {
  document.getElementById("info-panel").classList.remove("open");
  updateSelectedFilter("");
}

export function initUI() {
  initLegend();
  
  document.getElementById("info-panel-close").addEventListener("click", closeInfoPanel);
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeInfoPanel();
  });
}
