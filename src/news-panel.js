/**
 * news-panel.js
 * Scrollable "In the News" feed panel — lists all stories sorted newest-first.
 * Headline click → openInfoPanel for that unit (info panel overlays this one).
 * Summary is hidden by default; "Read more" expands it inline. External link
 * only appears when expanded.
 */

import { state } from "./state.js";
import { openInfoPanel, safeUrl } from "./ui.js";

export function initNewsPanel() {
  const panel     = document.getElementById("news-panel");
  const closeBtn  = document.getElementById("news-panel-close");
  const reopenBtn = document.getElementById("news-panel-reopen");
  const list      = document.getElementById("news-panel-list");

  if (!panel || !list) return;

  closeBtn.addEventListener("click", () => {
    panel.classList.add("closed");
    reopenBtn.classList.add("visible");
  });

  reopenBtn.addEventListener("click", () => {
    panel.classList.remove("closed");
    reopenBtn.classList.remove("visible");
  });

  renderPanel(list);
}

function renderPanel(list) {
  const stories = Object.values(state.storiesData || {});

  // Update legend badge
  const unitCount = Object.keys(state.storiesByUnit || {}).length;
  const legendLabel = document.getElementById("legend-news-label");
  if (legendLabel && unitCount > 0) {
    legendLabel.textContent = `In the news (${unitCount})`;
  }

  // Update header count
  const countEl = document.getElementById("news-panel-count");
  if (countEl) countEl.textContent = stories.length + " stor" + (stories.length === 1 ? "y" : "ies");

  if (!stories.length) {
    list.innerHTML = '<div class="news-panel-empty">No stories yet.</div>';
    return;
  }

  stories.sort((a, b) => {
    if (!a.date && !b.date) return 0;
    if (!a.date) return 1;
    if (!b.date) return -1;
    return b.date.localeCompare(a.date);
  });

  list.replaceChildren();

  for (const story of stories) {
    list.appendChild(buildCard(story));
  }
}

function buildCard(story) {
  const card = document.createElement("div");
  card.className = "news-card";

  const headline = document.createElement("div");
  headline.className = "news-card-headline";
  headline.textContent = story.headline;
  headline.addEventListener("click", () => {
    openInfoPanel(
      {
        Unit_Nm:   story.unit_name,
        Mang_Name: story.agency || "BLM",
        GIS_Acres: null,
        State_Nm:  null,
        Des_Tp:    null,
      },
      null,
      null
    );
  });

  const meta = document.createElement("div");
  meta.className = "news-card-meta";
  const parts = [];
  if (story.source) parts.push(story.source);
  if (story.date)   parts.push(fmtDate(story.date));
  meta.textContent = parts.join(" · ");

  const unitBadge = document.createElement("div");
  unitBadge.className = "news-card-unit";
  unitBadge.textContent = story.unit_name || "";

  card.appendChild(headline);
  card.appendChild(meta);
  card.appendChild(unitBadge);

  if (story.summary) {
    let expanded = false;

    const toggle = document.createElement("button");
    toggle.className = "news-card-toggle";
    toggle.textContent = "Read more";

    const summaryEl = document.createElement("div");
    summaryEl.className = "news-card-summary";
    summaryEl.textContent = story.summary;
    summaryEl.hidden = true;

    const linkEl = document.createElement("a");
    linkEl.className = "news-card-link";
    linkEl.href = safeUrl(story.url) || "#";
    linkEl.textContent = "Open article ↗";
    linkEl.target = "_blank";
    linkEl.rel = "noopener noreferrer";
    linkEl.hidden = true;

    toggle.addEventListener("click", () => {
      expanded = !expanded;
      summaryEl.hidden = !expanded;
      linkEl.hidden    = !expanded;
      toggle.textContent = expanded ? "Read less" : "Read more";
    });

    card.appendChild(toggle);
    card.appendChild(summaryEl);
    card.appendChild(linkEl);
  }

  return card;
}

function fmtDate(dateStr) {
  try {
    const d = new Date(dateStr + "T12:00:00");
    return d.toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  } catch {
    return dateStr;
  }
}
