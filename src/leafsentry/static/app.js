"use strict";

const tabTriage = document.querySelector("#tab-triage");
const tabSuitability = document.querySelector("#tab-suitability");
const panelTriage = document.querySelector("#panel-triage");
const panelSuitability = document.querySelector("#panel-suitability");

const form = document.querySelector("#upload-form");
const fileInput = document.querySelector("#file-input");
const dropZone = document.querySelector("#drop-zone");
const inspectButton = document.querySelector("#inspect-button");
const resetButton = document.querySelector("#reset-button");
const previewShell = document.querySelector("#preview-shell");
const previewImage = document.querySelector("#preview-image");
const previewName = document.querySelector("#preview-name");
const previewSize = document.querySelector("#preview-size");
const message = document.querySelector("#message");
const result = document.querySelector("#result");
const resultEmpty = document.querySelector("#result-empty");
const cropSelector = document.querySelector("#crop-selector");
const cropClassesList = document.querySelector("#crop-classes-list");
const cropScopeNote = document.querySelector("#crop-scope-note");
const cropUnavailableNote = document.querySelector("#crop-unavailable-note");
const cropUnavailableBody = document.querySelector("#crop-unavailable-body");
const curlSnippet = document.querySelector("#curl-snippet");
const copyCurlButton = document.querySelector("#copy-curl-button");

const suitForm = document.querySelector("#suitability-form");
const suitLat = document.querySelector("#suit-lat");
const suitLon = document.querySelector("#suit-lon");
const suitAuto = document.querySelector("#suit-auto");
const suitElev = document.querySelector("#suit-elev");
const suitSeason = document.querySelector("#suit-season");
const suitDrainage = document.querySelector("#suit-drainage");
const suitWater = document.querySelector("#suit-water");
const suitSubmit = document.querySelector("#suit-submit");
const suitMessage = document.querySelector("#suit-message");
const suitEmpty = document.querySelector("#suit-empty");
const suitResult = document.querySelector("#suit-result");
const geoButton = document.querySelector("#geo-button");
const oobPreset = document.querySelector("#oob-preset");

const DEFAULT_CROPS = [
  {
    crop: "bean",
    local_name: "Buncis",
    english_name: "Common bean",
    status: "ready",
    model: { id: "nateraw/vit-base-beans", revision: "41f85ace09a4613c2c65495b3b8465c4ceee1d00" },
    labels: ["angular_leaf_spot", "bean_rust", "healthy"],
    scope_note:
      "Calibrated ViT visual triage on pinned upstream bean dataset; model-level evidence, not field diagnosis.",
  },
  {
    crop: "paddy",
    local_name: "Padi sawah",
    english_name: "Rice (paddy)",
    status: "unconfigured",
    model: null,
    labels: [
      "bacterial_leaf_blight",
      "blast",
      "brown_spot",
      "downy_mildew",
      "normal",
      "tungro",
    ],
    scope_note:
      "Planned per ADR-0001 (Paddy Doctor taxonomy); fails closed until calibrated ONNX weights pass parity and OOD gates.",
  },
];

const RISK_FACTOR_LABELS = {
  off_season_wet: "Higher wet-season disease pressure",
  off_season_dry: "Dry-season moisture stress risk",
  off_season_transition: "Transitional weather variability",
  marginal_elevation: "Near elevation limit for this crop",
  outside_optimal_elevation: "Outside optimal elevation band",
  suboptimal_drainage: "Drainage needs bed/ridge management",
  poor_drainage: "High root-rot risk in poor drainage",
  rainfed_dry_risk: "Needs supplemental irrigation in dry spells",
  water_limited: "Water-limited under rainfed conditions",
};

const SOURCE_LABELS = {
  open_meteo: "Open-Meteo live lookup",
  open_meteo_cache: "Open-Meteo cached lookup",
  manual: "Manual input",
};

const FIELD_LABELS = {
  moderate: "Moderate",
  well_drained: "Well drained",
  poor: "Poor",
  rainfed: "Rainfed",
  irrigated: "Irrigated",
};

let previewUrl = null;
let triageCrops = DEFAULT_CROPS;
let selectedCrop = "bean";

function setText(selector, value) {
  const element = document.querySelector(selector);
  if (element) element.textContent = value;
}

function percent(value) {
  return value === null || value === undefined ? "—" : `${(value * 100).toFixed(1)}%`;
}

const DISEASE_DISPLAY_LABELS = {
  angular_leaf_spot: "Angular Leaf Spot · Bercak Daun Bersudut",
  bean_rust: "Bean Rust · Karat Daun",
  healthy: "Healthy · Sehat",
  bacterial_leaf_blight: "Bacterial Leaf Blight · Hawar Daun Bakteri",
  blast: "Blast · Blas Padi",
  brown_spot: "Brown Spot · Bercak Coklat",
  downy_mildew: "Downy Mildew · Bulai",
  normal: "Normal · Sehat",
  tungro: "Tungro · Virus Tungro",
};

function diseaseLabel(value) {
  return DISEASE_DISPLAY_LABELS[value] || titleCase(value);
}

function humanLabel(value) {
  return String(value).replaceAll("_", " ");
}

function titleCase(value) {
  const clean = humanLabel(value);
  return clean ? clean.charAt(0).toUpperCase() + clean.slice(1) : "";
}

function humanRisk(code) {
  return RISK_FACTOR_LABELS[code] || titleCase(code);
}

function clearChildren(element) {
  while (element.firstChild) element.removeChild(element.firstChild);
}

function activateMode(mode) {
  const isTriage = mode !== "suitability";
  tabTriage.setAttribute("aria-selected", String(isTriage));
  tabSuitability.setAttribute("aria-selected", String(!isTriage));
  panelTriage.hidden = !isTriage;
  panelSuitability.hidden = isTriage;
  const nextHash = isTriage ? "#triage" : "#suitability";
  if (window.location.hash !== nextHash) {
    history.replaceState(null, "", nextHash);
  }
}

tabTriage.addEventListener("click", () => activateMode("triage"));
tabSuitability.addEventListener("click", () => activateMode("suitability"));

function getSelectedCropMeta() {
  return triageCrops.find((item) => item.crop === selectedCrop) || triageCrops[0];
}

function cropBadgeSpec(status) {
  if (status === "ready") return { text: "Active", cls: "badge-ok" };
  if (status === "not_ready") return { text: "On-demand", cls: "badge-neutral" };
  return { text: "Planned · 503", cls: "badge-warn" };
}

function renderCropSelector() {
  clearChildren(cropSelector);
  triageCrops.forEach((item) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "crop-option";
    button.setAttribute("role", "radio");
    button.setAttribute("aria-checked", String(item.crop === selectedCrop));

    const top = document.createElement("div");
    top.className = "crop-option-top";

    const title = document.createElement("span");
    title.className = "crop-option-title";
    title.textContent = item.local_name;

    const spec = cropBadgeSpec(item.status);
    const status = document.createElement("span");
    status.className = `badge ${spec.cls}`;
    status.textContent = spec.text;

    const sub = document.createElement("span");
    sub.className = "crop-option-sub";
    sub.textContent = `${item.english_name} · ${item.labels.length} classes`;

    top.append(title, status);
    button.append(top, sub);
    button.addEventListener("click", () => {
      selectedCrop = item.crop;
      renderCropSelector();
    });
    cropSelector.appendChild(button);
  });

  const active = getSelectedCropMeta();
  clearChildren(cropClassesList);
  active.labels.forEach((label) => {
    const li = document.createElement("li");
    li.textContent = humanLabel(label);
    cropClassesList.appendChild(li);
  });
  cropScopeNote.textContent = active.scope_note;

  const isUnconfigured = active.status === "unconfigured";
  cropUnavailableNote.hidden = !isUnconfigured;
  if (isUnconfigured) {
    cropUnavailableBody.textContent =
      `No calibrated ${active.english_name.toLowerCase()} weights are active yet. Submitting with crop=${active.crop} intentionally returns HTTP 503 (crop_model_unavailable) rather than running the bean classifier on the wrong plant.`;
  }

  setText(
    "#sample-strip-label",
    active.crop === "paddy" ? "Try a paddy sample" : "Try a bean sample",
  );
  document.querySelectorAll(".sample-chip[data-crop]").forEach((chip) => {
    chip.hidden = chip.dataset.crop !== active.crop;
  });

  curlSnippet.textContent = `curl --fail-with-body \\\n  -F 'file=@leaf.jpg' \\\n  '${window.location.origin}/v1/predictions?crop=${encodeURIComponent(active.crop)}'`;
}

async function loadCropRegistry() {
  try {
    const response = await fetch("/v1/predictions/crops", {
      headers: { Accept: "application/json" },
    });
    if (!response.ok) return;
    const payload = await response.json();
    if (Array.isArray(payload.crops) && payload.crops.length > 0) {
      triageCrops = payload.crops;
      renderCropSelector();
    }
  } catch (_error) {
    // Keep built-in fallback crop metadata when offline.
  }
}

function clearSampleActive() {
  document.querySelectorAll(".sample-chip.active").forEach((el) => el.classList.remove("active"));
}

function setFile(file, activeSampleChip = null) {
  if (!file) return;
  clearSampleActive();
  if (activeSampleChip) activeSampleChip.classList.add("active");
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = URL.createObjectURL(file);
  previewImage.src = previewUrl;
  previewName.textContent = file.name || "Selected image";
  previewSize.textContent = `${(file.size / 1024).toFixed(1)} KB`;
  previewShell.hidden = false;
  dropZone.hidden = true;
  resetButton.hidden = false;
  inspectButton.disabled = false;
  inspectButton.textContent = "Inspect image";
  message.textContent = "";
  message.classList.remove("neutral");
  result.hidden = true;
  resultEmpty.hidden = false;
}

function resetConsole() {
  clearSampleActive();
  if (previewUrl) URL.revokeObjectURL(previewUrl);
  previewUrl = null;
  form.reset();
  previewImage.removeAttribute("src");
  previewShell.hidden = true;
  dropZone.hidden = false;
  resetButton.hidden = true;
  inspectButton.disabled = true;
  inspectButton.textContent = "Inspect image";
  inspectButton.removeAttribute("aria-busy");
  message.textContent = "";
  message.classList.remove("neutral");
  result.hidden = true;
  resultEmpty.hidden = false;
  fileInput.focus();
}

function renderScores(scores) {
  const list = document.querySelector("#score-list");
  clearChildren(list);
  if (!scores || scores.length === 0) {
    const empty = document.createElement("p");
    empty.className = "sub-copy";
    empty.textContent = "No class scores were produced because the image stopped at the quality gate.";
    list.appendChild(empty);
    return;
  }
  scores.forEach((score) => {
    const row = document.createElement("div");
    const label = document.createElement("span");
    const track = document.createElement("span");
    const fill = document.createElement("span");
    const value = document.createElement("span");
    row.className = "score-row";
    label.className = "score-label";
    track.className = "score-track";
    fill.className = "score-fill";
    value.className = "score-value";
    label.textContent = diseaseLabel(score.label);
    fill.style.width = `${Math.max(0, Math.min(100, score.probability * 100))}%`;
    value.textContent = percent(score.probability);
    track.appendChild(fill);
    row.append(label, track, value);
    list.appendChild(row);
  });
}

function appendMetric(list, name, value) {
  const row = document.createElement("div");
  const term = document.createElement("dt");
  const detail = document.createElement("dd");
  term.textContent = name;
  detail.textContent = value;
  row.append(term, detail);
  list.appendChild(row);
}

function renderResult(payload) {
  const accepted = payload.decision === "accepted";
  const badge = document.querySelector("#decision-badge");
  badge.textContent = accepted ? "Accepted" : "Abstained";
  badge.className = `badge ${accepted ? "badge-ok" : "badge-warn"}`;

  setText("#result-label", accepted ? diseaseLabel(payload.prediction) : "Needs human review");
  setText(
    "#result-reason",
    accepted
      ? "Prediction cleared both confidence and class-separation policy thresholds."
      : `Abstained due to: ${payload.abstention_reasons.map(humanLabel).join(", ")}.`
  );
  setText("#confidence-value", percent(payload.confidence));
  setText("#margin-value", percent(payload.margin));
  setText("#entropy-value", percent(payload.normalized_entropy));
  setText("#latency-value", `${payload.latency_ms.toFixed(1)} ms`);
  renderScores(payload.scores);

  const findings = payload.quality.findings;
  setText(
    "#quality-summary",
    payload.quality.passed
      ? "Image passed resolution, exposure, contrast, and sharpness gates."
      : `Quality findings: ${findings.map(humanLabel).join(", ")}.`
  );

  const qualityList = document.querySelector("#quality-metrics");
  clearChildren(qualityList);
  const metrics = payload.quality.metrics;
  appendMetric(qualityList, "Dimensions", `${metrics.width} × ${metrics.height}`);
  appendMetric(qualityList, "Format", metrics.format);
  appendMetric(qualityList, "Quality gate", payload.quality.passed ? "Passed" : "Rejected");
  appendMetric(qualityList, "Brightness", metrics.mean_brightness.toFixed(1));
  appendMetric(qualityList, "Contrast", metrics.contrast.toFixed(1));
  appendMetric(qualityList, "Sharpness", metrics.sharpness.toFixed(1));

  setText("#request-id", payload.request_id);
  setText("#result-crop", payload.crop || selectedCrop);
  setText("#model-revision", payload.model.revision);
  setText(
    "#policy-summary",
    `confidence >= ${payload.policy.min_confidence.toFixed(2)} · margin >= ${payload.policy.min_margin.toFixed(2)} · temp ${payload.policy.temperature.toFixed(2)}`
  );

  resultEmpty.hidden = true;
  result.hidden = false;
  result.focus({ preventScroll: true });
}

fileInput.addEventListener("change", () => setFile(fileInput.files[0]));
resetButton.addEventListener("click", resetConsole);
["dragenter", "dragover"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.add("dragging");
  });
});
["dragleave", "drop"].forEach((eventName) => {
  dropZone.addEventListener(eventName, (event) => {
    event.preventDefault();
    dropZone.classList.remove("dragging");
  });
});
dropZone.addEventListener("drop", (event) => {
  const file = event.dataTransfer.files[0];
  if (!file) return;
  const transfer = new DataTransfer();
  transfer.items.add(file);
  fileInput.files = transfer.files;
  setFile(file);
});

copyCurlButton.addEventListener("click", async () => {
  try {
    await navigator.clipboard.writeText(curlSnippet.textContent || "");
    copyCurlButton.textContent = "Copied";
    setTimeout(() => {
      copyCurlButton.textContent = "Copy curl";
    }, 1800);
  } catch (_error) {
    // Clipboard unavailable; snippet remains selectable.
  }
});

async function runInspection(file) {
  if (!file) return;
  const sampleChips = document.querySelectorAll(".sample-chip");
  sampleChips.forEach((chip) => {
    chip.disabled = true;
  });
  inspectButton.disabled = true;
  inspectButton.setAttribute("aria-busy", "true");
  inspectButton.textContent = "Inspecting…";
  message.classList.add("neutral");
  message.textContent = "Inspecting image quality and calibrated uncertainty…";
  try {
    const data = new FormData();
    data.append("file", file);
    const query = selectedCrop === "bean" ? "" : `?crop=${encodeURIComponent(selectedCrop)}`;
    const response = await fetch(`/v1/predictions${query}`, { method: "POST", body: data });
    const payload = await response.json();
    if (!response.ok) {
      const code = payload.error?.code ? ` (${payload.error.code})` : "";
      throw new Error(`${payload.error?.message || "Inspection failed."}${code}`);
    }
    message.textContent = "";
    message.classList.remove("neutral");
    renderResult(payload);
    checkReadiness();
  } catch (error) {
    message.classList.remove("neutral");
    message.textContent = error instanceof Error ? error.message : "Inspection failed.";
  } finally {
    sampleChips.forEach((chip) => {
      chip.disabled = false;
    });
    inspectButton.disabled = false;
    inspectButton.textContent = "Inspect image";
    inspectButton.removeAttribute("aria-busy");
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  runInspection(fileInput.files[0]);
});

document.querySelectorAll(".sample-chip").forEach((chip) => {
  chip.addEventListener("click", async () => {
    const sampleUrl = chip.dataset.sample;
    const filename = chip.dataset.filename || "sample.jpg";
    const chipCrop = chip.dataset.crop || "bean";
    if (!sampleUrl) return;
    if (selectedCrop !== chipCrop) {
      selectedCrop = chipCrop;
      renderCropSelector();
    }
    try {
      const response = await fetch(sampleUrl);
      if (!response.ok) throw new Error("Failed to load sample image.");
      const blob = await response.blob();
      const sampleFile = new File([blob], filename, { type: blob.type || "image/jpeg" });
      const transfer = new DataTransfer();
      transfer.items.add(sampleFile);
      fileInput.files = transfer.files;
      setFile(sampleFile, chip);
      await runInspection(sampleFile);
    } catch (error) {
      message.classList.remove("neutral");
      message.textContent = error instanceof Error ? error.message : "Failed to load sample image.";
    }
  });
});

function renderSuitability(payload) {
  const accepted = payload.decision === "accepted";
  const badge = document.querySelector("#suit-decision-badge");
  badge.textContent = accepted ? "Accepted" : "Abstained";
  badge.className = `badge ${accepted ? "badge-ok" : "badge-warn"}`;

  setText(
    "#suit-zone-label",
    accepted ? `${titleCase(payload.agro_zone)} zone` : "Out of coverage"
  );
  setText(
    "#suit-summary-copy",
    accepted
      ? `${payload.recommendations.length} Indonesian crop profiles ranked for this location and field profile.`
      : `Abstained due to: ${payload.abstention_reasons.map(humanLabel).join(", ")}.`
  );

  const env = payload.environment || {};
  setText(
    "#suit-env-elev",
    env.elevation_m !== null && env.elevation_m !== undefined
      ? `${Number(env.elevation_m).toLocaleString("en-US")} m`
      : "—"
  );
  setText(
    "#suit-env-rain",
    env.recent_14d_rainfall_mm !== null && env.recent_14d_rainfall_mm !== undefined
      ? `${env.recent_14d_rainfall_mm.toFixed(1)} mm`
      : "—"
  );
  setText("#suit-env-season", env.season ? titleCase(env.season) : "—");
  const drainLabel = FIELD_LABELS[suitDrainage.value] || titleCase(suitDrainage.value);
  const waterLabel = FIELD_LABELS[suitWater.value] || titleCase(suitWater.value);
  setText("#suit-env-field", `${drainLabel} · ${waterLabel}`);

  const srcText = env.elevation_source ? SOURCE_LABELS[env.elevation_source] || titleCase(env.elevation_source) : "";
  setText(
    "#suit-provenance",
    srcText ? `Environmental data source: ${srcText}.` : ""
  );

  const recBlock = document.querySelector("#suit-rec-block");
  const recList = document.querySelector("#suit-rec-list");
  clearChildren(recList);

  if (accepted && Array.isArray(payload.recommendations)) {
    recBlock.hidden = false;
    payload.recommendations.forEach((item, index) => {
      const card = document.createElement("div");
      card.className = "rec-item";

      const top = document.createElement("div");
      top.className = "rec-top";

      const heading = document.createElement("div");
      heading.className = "rec-heading";

      const rank = document.createElement("span");
      rank.className = "rec-rank";
      rank.textContent = `#${index + 1}`;

      const title = document.createElement("span");
      title.className = "rec-title";
      title.textContent = `${item.local_name} (${item.english_name})`;

      heading.append(rank, title);

      const scorePct = Math.round(item.score * 100);
      const tier = document.createElement("span");
      const tierClass =
        item.suitability_tier === "high"
          ? "badge-ok"
          : item.suitability_tier === "moderate"
            ? "badge-warn"
            : "badge-neutral";
      tier.className = `badge ${tierClass}`;
      tier.textContent = `${titleCase(item.suitability_tier)} · ${scorePct}%`;

      top.append(heading, tier);

      const bar = document.createElement("div");
      bar.className = "rec-bar";
      const barFill = document.createElement("div");
      barFill.className = `rec-bar-fill ${item.suitability_tier}`;
      barFill.style.width = `${Math.max(4, Math.min(100, scorePct))}%`;
      bar.appendChild(barFill);

      const notes = document.createElement("p");
      notes.className = "rec-notes";
      notes.textContent = item.planting_notes;

      card.append(top, bar, notes);

      if (Array.isArray(item.risk_factors) && item.risk_factors.length > 0) {
        const risks = document.createElement("div");
        risks.className = "rec-risks";
        item.risk_factors.forEach((code) => {
          const pill = document.createElement("span");
          pill.className = "risk-pill";
          pill.textContent = humanRisk(code);
          risks.appendChild(pill);
        });
        card.appendChild(risks);
      }

      if (item.leafsentry_triage_supported) {
        const footer = document.createElement("div");
        footer.className = "rec-footer";

        const tag = document.createElement("span");
        tag.className = "rec-triage-tag";
        tag.textContent = "Visual leaf triage available";

        const action = document.createElement("button");
        action.type = "button";
        action.className = "rec-action";
        action.textContent = "Open Leaf Triage";
        action.addEventListener("click", () => {
          selectedCrop = item.crop_id === "padi_sawah" ? "paddy" : "bean";
          renderCropSelector();
          activateMode("triage");
          window.scrollTo({ top: 0, behavior: "smooth" });
        });

        footer.append(tag, action);
        card.appendChild(footer);
      }

      recList.appendChild(card);
    });
  } else {
    recBlock.hidden = true;
  }

  setText("#suit-disclaimer", payload.disclaimer || "");
  suitEmpty.hidden = true;
  suitResult.hidden = false;
  suitResult.focus({ preventScroll: true });
}

async function runSuitability() {
  suitSubmit.disabled = true;
  suitSubmit.setAttribute("aria-busy", "true");
  suitSubmit.textContent = "Screening…";
  suitMessage.classList.add("neutral");
  suitMessage.textContent = "Resolving agro-climatic profile…";

  try {
    const body = {
      latitude: Number(suitLat.value),
      longitude: Number(suitLon.value),
      auto_lookup: Boolean(suitAuto.checked),
      soil_drainage: suitDrainage.value,
      water_access: suitWater.value,
    };
    if (suitElev.value.trim() !== "") {
      body.elevation_m = Number(suitElev.value);
    }
    if (suitSeason.value) {
      body.season = suitSeason.value;
    }

    const response = await fetch("/v1/suitability", {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json" },
      body: JSON.stringify(body),
    });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error?.message || `Suitability request failed (HTTP ${response.status}).`);
    }
    suitMessage.textContent = "";
    suitMessage.classList.remove("neutral");
    renderSuitability(payload);
  } catch (error) {
    suitMessage.classList.remove("neutral");
    suitMessage.textContent = error instanceof Error ? error.message : "Suitability screening failed.";
  } finally {
    suitSubmit.disabled = false;
    suitSubmit.textContent = "Screen suitability";
    suitSubmit.removeAttribute("aria-busy");
  }
}

suitForm.addEventListener("submit", (event) => {
  event.preventDefault();
  runSuitability();
});

function selectLocationPreset(lat, lon, activeEl) {
  document.querySelectorAll(".preset-chip").forEach((el) => el.classList.remove("active"));
  if (activeEl) activeEl.classList.add("active");
  suitLat.value = lat;
  suitLon.value = lon;
  suitAuto.checked = true;
  suitElev.value = "";
  suitSeason.value = "";
  runSuitability();
}

document.querySelectorAll(".preset-chip").forEach((chip) => {
  chip.addEventListener("click", () => selectLocationPreset(chip.dataset.lat, chip.dataset.lon, chip));
});

if (oobPreset) {
  oobPreset.addEventListener("click", () => selectLocationPreset(oobPreset.dataset.lat, oobPreset.dataset.lon, null));
}

geoButton.addEventListener("click", () => {
  if (!navigator.geolocation) {
    suitMessage.classList.remove("neutral");
    suitMessage.textContent = "Browser geolocation is not available; enter coordinates manually.";
    return;
  }
  suitMessage.classList.add("neutral");
  suitMessage.textContent = "Requesting browser location…";
  navigator.geolocation.getCurrentPosition(
    (pos) => selectLocationPreset(pos.coords.latitude.toFixed(4), pos.coords.longitude.toFixed(4), null),
    (err) => {
      suitMessage.classList.remove("neutral");
      suitMessage.textContent = `Location access declined or unavailable (${err.message}).`;
    },
    { enableHighAccuracy: false, timeout: 8000, maximumAge: 300000 }
  );
});

async function checkReadiness() {
  const state = document.querySelector("#model-state");
  try {
    const response = await fetch("/health/ready", { headers: { Accept: "application/json" } });
    const payload = await response.json();
    const isReady = response.ok;
    const isStandby = !isReady && payload && payload.status === "not_ready";
    state.classList.toggle("ready", isReady);
    state.classList.toggle("standby", isStandby);
    state.classList.toggle("unavailable", !isReady && !isStandby);
    const shortRev = payload.model && payload.model.revision ? payload.model.revision.slice(0, 8) : "";
    if (isReady) {
      setText("#model-state-text", `Model ready${shortRev ? ` · ${shortRev}` : ""}`);
    } else if (isStandby) {
      setText("#model-state-text", "Model on-demand");
    } else {
      setText("#model-state-text", "API unavailable");
    }
    if (payload.model && payload.model.revision) {
      state.title = `${payload.model.id} @ ${payload.model.revision}`;
    }
  } catch (_error) {
    state.classList.remove("ready", "standby");
    state.classList.add("unavailable");
    setText("#model-state-text", "API unavailable");
  }
}

if (window.location.hash === "#suitability") {
  activateMode("suitability");
}
renderCropSelector();
loadCropRegistry();
checkReadiness();
