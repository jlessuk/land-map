/**
 * review.js
 * Approval queue: list pending candidates, click through to read each one
 * yourself, then pick the unit + write a summary to approve, or reject.
 * No automated matching happens here — that's the point.
 */

import "./review.css";
import { WORKER_URL } from "./config.js";

const SECRET_KEY = "land-map-review-secret";

const TAG_OPTIONS = ["sale-risk", "budget-cut", "legislation", "public-comment", "wildlife-management", "forest-plan"];

let unitIndex = []; // [{n, a, b, s, t}, ...] from search-index.json

// Same as safeUrl in ui.js, copied so this page doesn't pull in the map bundle.
function safeUrl(url) {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? url : null;
  } catch {
    return null;
  }
}

// sessionStorage, not localStorage: the key also authorizes R2 uploads, so it
// shouldn't persist on disk or be readable from other tabs on this origin.
function getSecret()   { return sessionStorage.getItem(SECRET_KEY); }
function setSecret(v)  { sessionStorage.setItem(SECRET_KEY, v); }
function clearSecret() { sessionStorage.removeItem(SECRET_KEY); }

async function authedFetch(path, options = {}) {
  const resp = await fetch(`${WORKER_URL}${path}`, {
    ...options,
    headers: { ...(options.headers || {}), Authorization: `Bearer ${getSecret()}` },
  });
  if (resp.status === 401) {
    clearSecret();
    showAuthGate("Access key rejected — try again.");
    throw new Error("unauthorized");
  }
  return resp;
}

function searchUnits(query) {
  const q = query.trim().toLowerCase();
  if (q.length < 2) return [];
  return unitIndex.filter((u) => u.n.toLowerCase().includes(q)).slice(0, 15);
}

function showAuthGate(message) {
  document.getElementById("auth-gate").style.display = "";
  document.getElementById("review-app").style.display = "none";
  document.getElementById("auth-error").textContent = message || "";
}

function showApp() {
  document.getElementById("auth-gate").style.display = "none";
  document.getElementById("review-app").style.display = "";
}

async function loadPending() {
  const resp = await authedFetch("/pending");
  if (!resp.ok) throw new Error("failed to load pending");
  renderList(await resp.json());
}

function renderList(stories) {
  const list  = document.getElementById("review-list");
  const empty = document.getElementById("review-empty");

  list.replaceChildren();
  for (const story of stories) list.appendChild(buildCard(story));
  refreshCount();
  empty.style.display = stories.length ? "none" : "";
}

function refreshCount() {
  const list = document.getElementById("review-list");
  document.getElementById("review-count").textContent = `${list.children.length} pending`;
  document.getElementById("review-empty").style.display = list.children.length ? "none" : "";
}

function buildCard(story) {
  const card = document.createElement("div");
  card.className = "review-card";

  const headline = document.createElement("a");
  headline.className = "review-headline";
  headline.textContent = story.headline;
  headline.href = safeUrl(story.url) || "#";
  headline.target = "_blank";
  headline.rel = "noopener noreferrer";

  const meta = document.createElement("div");
  meta.className = "review-meta";
  meta.textContent = [story.source, story.date, story.query && `via "${story.query}"`]
    .filter(Boolean)
    .join(" · ");

  // ── Unit picker ──────────────────────────────────────────────────────────
  const unitField  = document.createElement("div");
  unitField.className = "review-field";
  const unitLabel  = document.createElement("label");
  unitLabel.textContent = "Land unit";
  const unitInput  = document.createElement("input");
  unitInput.type = "text";
  unitInput.placeholder = "Search for a unit…";
  unitInput.autocomplete = "off";
  const unitResults = document.createElement("div");
  unitResults.className = "review-unit-results";

  let selectedUnit = null;

  unitInput.addEventListener("input", () => {
    selectedUnit = null;
    updateApproveState();
    unitResults.replaceChildren();
    for (const u of searchUnits(unitInput.value)) {
      const item = document.createElement("div");
      item.className = "review-unit-result";
      item.textContent = u.n;
      item.addEventListener("click", () => {
        selectedUnit = u;
        unitInput.value = u.n;
        unitResults.replaceChildren();
        updateApproveState();
      });
      unitResults.appendChild(item);
    }
  });

  unitField.append(unitLabel, unitInput, unitResults);

  // ── Summary ──────────────────────────────────────────────────────────────
  const summaryField = document.createElement("div");
  summaryField.className = "review-field";
  const summaryLabel = document.createElement("label");
  summaryLabel.textContent = "Summary";
  const summaryInput = document.createElement("textarea");
  summaryInput.placeholder = "What's happening, in your own words…";
  summaryInput.rows = 3;
  summaryInput.addEventListener("input", updateApproveState);
  summaryField.append(summaryLabel, summaryInput);

  // ── Tags ─────────────────────────────────────────────────────────────────
  const tagsField = document.createElement("div");
  tagsField.className = "review-field review-tags";
  const tagChecks = TAG_OPTIONS.map((tag) => {
    const label = document.createElement("label");
    label.className = "review-tag-check";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.value = tag;
    label.append(cb, " " + tag.replace(/-/g, " "));
    tagsField.appendChild(label);
    return cb;
  });

  // ── Actions ──────────────────────────────────────────────────────────────
  const actions = document.createElement("div");
  actions.className = "review-actions";

  const approveBtn = document.createElement("button");
  approveBtn.className = "review-btn review-btn-approve";
  approveBtn.textContent = "Approve";
  approveBtn.disabled = true;

  const rejectBtn = document.createElement("button");
  rejectBtn.className = "review-btn review-btn-reject";
  rejectBtn.textContent = "Reject";

  function updateApproveState() {
    approveBtn.disabled = !selectedUnit || !summaryInput.value.trim();
  }

  function setBusy(busy) {
    approveBtn.disabled = busy || !selectedUnit || !summaryInput.value.trim();
    rejectBtn.disabled  = busy;
  }

  approveBtn.addEventListener("click", async () => {
    setBusy(true);
    try {
      await authedFetch(`/approve/${story.id}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          unit_name:   selectedUnit.n,
          agency:      selectedUnit.a,
          state_nm:    selectedUnit.s,
          total_acres: selectedUnit.t,
          bounds:      JSON.stringify(selectedUnit.b),
          summary:     summaryInput.value.trim(),
          tags:        tagChecks.filter((c) => c.checked).map((c) => c.value),
        }),
      });
      card.remove();
      refreshCount();
    } catch {
      setBusy(false);
    }
  });

  rejectBtn.addEventListener("click", async () => {
    setBusy(true);
    try {
      await authedFetch(`/reject/${story.id}`, { method: "POST" });
      card.remove();
      refreshCount();
    } catch {
      setBusy(false);
    }
  });

  actions.append(approveBtn, rejectBtn);
  card.append(headline, meta, unitField, summaryField, tagsField, actions);
  return card;
}

async function init() {
  localStorage.removeItem(SECRET_KEY); // drop the copy older versions persisted
  document.getElementById("auth-submit").addEventListener("click", onAuthSubmit);
  document.getElementById("auth-input").addEventListener("keydown", (e) => {
    if (e.key === "Enter") onAuthSubmit();
  });

  const resp = await fetch("/data/search-index.json");
  unitIndex = await resp.json();

  if (getSecret()) {
    try {
      await loadPending();
      showApp();
    } catch {
      /* showAuthGate already triggered inside authedFetch */
    }
  } else {
    showAuthGate();
  }
}

async function onAuthSubmit() {
  const input = document.getElementById("auth-input");
  if (!input.value.trim()) return;
  setSecret(input.value.trim());
  try {
    await loadPending();
    showApp();
  } catch {
    /* stays on auth gate with error shown */
  }
}

init();
