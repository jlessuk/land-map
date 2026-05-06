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

  const riskHeadingLabel = document.createElement("label");
  riskHeadingLabel.className = "legend-story-heading";
  riskHeadingLabel.style.display = "flex";
  riskHeadingLabel.style.alignItems = "center";
  riskHeadingLabel.style.cursor = "pointer";

  const riskToggleCb = document.createElement("input");
  riskToggleCb.type = "checkbox";
  riskToggleCb.checked = true;
  riskToggleCb.style.marginRight = "6px";
  
  const riskHeadingText = document.createElement("span");
  riskHeadingText.textContent = "At-Risk Parcels";
  
  riskHeadingLabel.appendChild(riskToggleCb);
  riskHeadingLabel.appendChild(riskHeadingText);
  legend.appendChild(riskHeadingLabel);

  riskToggleCb.addEventListener("change", () => {
    state.showRiskLayer = riskToggleCb.checked;
    applyVisibility();
  });

  const riskStyles = [
    { label: "Level 1: Watch", border: "1.5px dashed #D49A33", casing: "#FFD580" },
    { label: "Level 2: Elevated", border: "2px solid #D48A1A", casing: "#FFC04D" },
    { label: "Level 3: High", border: "3px solid #D46600", casing: "#FF9933" },
    { label: "Level 4: Critical", border: "4px solid #CC3300", casing: "#FF6600" },
    { label: "Level 5: Active", border: "5px solid #990000", casing: "#FF0000" },
    { label: "Administrative", border: "2px dotted #4A7BA7", casing: "#A0C0E0" }
  ];

  for (const style of riskStyles) {
    const row = document.createElement("div");
    row.className = "legend-story-row";
    
    const dash = document.createElement("div");
    dash.className = "legend-story-dash";
    dash.style.height = "8px";
    dash.style.marginTop = "2px";
    if (style.border) {
      // Border style: casing color as background, colored border on top
      dash.style.background = style.casing;
      dash.style.border = style.border;
    } else {
      // Fill style (e.g. Baseline): solid swatch with opacity to suggest the tint
      dash.style.background = style.casing;
      dash.style.opacity = "0.7";
      dash.style.borderRadius = "2px";
    }

    const span = document.createElement("span");
    span.textContent = style.label;
    span.style.fontSize = "0.85em";

    row.appendChild(dash);
    row.appendChild(span);
    legend.appendChild(row);
  }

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
