import { state, hidden, DEFAULT_HIDDEN, RISK_TAGS, agencyLabels, RISK_LAYER_ENABLED } from './state.js';
import { GROUPS, formatDesType, getAgencyLabel, agencyColors } from './data.js';
import { applyVisibility, updateSelectedFilter } from './map.js';
import { THREAT_LABELS, THREAT_COLORS, billWebUrl, stateRepUrl, formatActionDate } from './congress.js';

export function safeUrl(url) {
  try {
    const u = new URL(url);
    return (u.protocol === "https:" || u.protocol === "http:") ? url : null;
  } catch { return null; }
}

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

  // RISK_LAYER_ENABLED: entire At-Risk Parcels legend section hidden when flag is false.
  // Re-enable by setting RISK_LAYER_ENABLED = true in state.js.
  if (RISK_LAYER_ENABLED) {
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
  }

  // News pin legend entry — always shown
  const newsDivider = document.createElement("hr");
  newsDivider.className = "legend-divider";
  legend.appendChild(newsDivider);

  const newsRow = document.createElement("div");
  newsRow.className = "legend-news-row";

  const newsDot = document.createElement("div");
  newsDot.className = "legend-news-dot";

  const newsLabel = document.createElement("span");
  newsLabel.id = "legend-news-label";
  newsLabel.className = "legend-news-label";
  newsLabel.textContent = "In the news";

  newsRow.appendChild(newsDot);
  newsRow.appendChild(newsLabel);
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

export function showTooltip(x, y, topProps, parentProps, riskProps) {
  const tooltip = document.getElementById("tooltip");
  const unitName   = topProps.Unit_Nm;
  const agencyCode = topProps.Mang_Name;
  const desLabel   = formatDesType(topProps.Des_Tp);

  // Build tooltip with DOM — never innerHTML with tile data
  tooltip.replaceChildren();

  const nameEl = document.createElement("strong");
  nameEl.textContent = unitName || "Unknown Unit";
  tooltip.appendChild(nameEl);

  if (parentProps) {
    const prefix = desLabel ? desLabel + " within" : "within";
    state.parentLineText = prefix + " " + parentProps.Unit_Nm;
    const parentEl = document.createElement("span");
    parentEl.className = "tip-parent";
    parentEl.textContent = state.parentLineText;
    tooltip.appendChild(parentEl);
  } else {
    state.parentLineText = "";
  }

  const agencyEl = document.createElement("span");
  agencyEl.className = "tip-agency";
  agencyEl.textContent = getAgencyLabel(agencyCode);
  tooltip.appendChild(agencyEl);

  if (riskProps && riskProps.risk_level) {
    const riskEl = document.createElement("div");
    riskEl.className = "tip-risk";
    riskEl.style.color = "#d9381e";
    riskEl.style.fontWeight = "600";
    riskEl.style.fontSize = "0.95em";
    riskEl.style.marginTop = "6px";
    
    let label = riskProps.risk_label || `Level ${riskProps.risk_level}`;
    riskEl.textContent = `⚠️ At Risk: ${label}`;
    tooltip.appendChild(riskEl);
  }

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

export function openInfoPanel(props, parentProps, riskProps) {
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
  
  let metaParts = [];
  if (props.GIS_Acres) metaParts.push(Math.round(props.GIS_Acres).toLocaleString() + " acres");
  if (props.State_Nm) metaParts.push(props.State_Nm);
  infoPanelMeta.textContent = metaParts.join(" · ") || "Unit Details";

  const riskContainer = document.getElementById("info-panel-risk");
  if (riskProps && riskProps.risk_level) {
    const lvl = Number(riskProps.risk_level);

    // Background/border tint by severity
    let bgColor     = "#fff0f0";
    let borderColor = "#ffcccc";
    if (riskProps.threat_type === "administrative" || riskProps.risk_level === "Administrative") {
      bgColor = "#eef4fa"; borderColor = "#cce0f5";
    } else if (riskProps.risk_level === "Baseline") {
      bgColor = "#f0f0f0"; borderColor = "#cccccc";
    } else if (lvl <= 2) {
      bgColor = "#fff8e6"; borderColor = "#ffe0b2";
    }
    riskContainer.style.background  = bgColor;
    riskContainer.style.border      = `1px solid ${borderColor}`;
    riskContainer.style.borderRadius = "6px";
    riskContainer.style.marginTop    = "12px";
    riskContainer.style.fontSize     = "13px";
    riskContainer.style.overflow     = "hidden";

    // Level label
    const label = riskProps.risk_label || `Level ${riskProps.risk_level}`;
    document.getElementById("info-panel-risk-label").textContent = `At Risk: ${label}`;

    // Threat type badge
    const badge = document.getElementById("info-panel-threat-badge");
    const tt    = riskProps.threat_type;
    if (tt && THREAT_LABELS[tt]) {
      const col = THREAT_COLORS[tt] || "#888";
      badge.textContent      = THREAT_LABELS[tt];
      badge.style.cssText    = `background:${col}1a;color:${col};border-color:${col}44;display:inline-block;`;
    } else {
      badge.style.display = "none";
    }

    // Bill title
    const titleEl = document.getElementById("info-panel-risk-bill-title");
    if (riskProps.bill_title) {
      titleEl.textContent  = riskProps.bill_title;
      titleEl.style.display = "block";
    } else {
      titleEl.style.display = "none";
    }

    // Bill ID + action text
    document.getElementById("info-panel-risk-bill-id").textContent =
      riskProps.bill_id ? riskProps.bill_id + " · " : "";
    document.getElementById("info-panel-risk-action").textContent =
      riskProps.latest_action || "Administrative Action";

    // Last-action date
    const dateEl = document.getElementById("info-panel-risk-date");
    const formatted = formatActionDate(riskProps.latest_action_date);
    if (formatted) {
      dateEl.textContent  = "Last action: " + formatted;
      dateEl.style.display = "block";
    } else {
      dateEl.style.display = "none";
    }

    // Congress.gov bill link
    const billLink = document.getElementById("info-panel-bill-link");
    const webUrl   = billWebUrl(riskProps.bill_id);
    if (webUrl) {
      billLink.href         = webUrl;
      billLink.style.display = "inline-block";
    } else {
      billLink.style.display = "none";
    }

    // State delegation rep link
    const repLink  = document.getElementById("info-panel-rep-link");
    const stateName = (riskProps.state_nm) || props.State_Nm;
    const repUrl   = stateRepUrl(stateName);
    if (repUrl) {
      repLink.href         = repUrl;
      repLink.style.display = "inline-block";
    } else {
      repLink.style.display = "none";
    }

    riskContainer.style.display = "block";
  } else {
    riskContainer.style.display = "none";
  }

  const emptyEl = document.getElementById("info-panel-empty");
  emptyEl.style.display = (!entry && !stories.length && !riskProps) ? "" : "none";
  
  const noticeEl = document.getElementById("info-panel-parent-notice");
  if (usingParentData) {
    noticeEl.replaceChildren();
    const b = document.createElement("strong");
    b.textContent = "Note:";
    noticeEl.appendChild(b);
    noticeEl.appendChild(document.createTextNode(" Showing information for the " + localParentText + "."));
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
      a.href = safeUrl(link.url) || "#";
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
      a.href = safeUrl(story.url) || "#";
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

  const riskLevel = riskProps ? riskProps.risk_level : null;
  updateSelectedFilter(unitName, riskLevel, props.Mang_Name);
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
