const readyPill = document.getElementById("readyPill");

function escapeHtml(value) {
  return String(value == null ? "" : value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function getApiHeaders(extra) {
  const headers = Object.assign({}, extra || {});
  try {
    const apiKey = window.sessionStorage ? window.sessionStorage.getItem("pv_api_key") : "";
    if (apiKey) {
      headers["X-API-Key"] = apiKey;
    }
  } catch (_err) {}
  return headers;
}
const runtimeInfoBadge = document.getElementById("runtimeInfoBadge");
const scanSummaryPill = document.getElementById("scanSummaryPill");
const kpiTotalScans = document.getElementById("kpiTotalScans");
const kpiUniquePlates = document.getElementById("kpiUniquePlates");
const kpiAvgLatency = document.getElementById("kpiAvgLatency");
const kpiCacheRate = document.getElementById("kpiCacheRate");
const kpiWatchlistCount = document.getElementById("kpiWatchlistCount");
const kpiAlQueued = document.getElementById("kpiAlQueued");
const kpiCountriesCount = document.getElementById("kpiCountriesCount");
const runtimeMetricsStrip = document.getElementById("runtimeMetricsStrip");
const clearCacheBtn = document.getElementById("clearCacheBtn");
const countrySelect = document.getElementById("countryCode");
const dropZone = document.getElementById("dropZone");
const dropZoneSub = document.getElementById("dropZoneSub");
const imageInput = document.getElementById("imageInput");
const scanImageBtn = document.getElementById("scanImageBtn");
const checkQualityBtn = document.getElementById("checkQualityBtn");
const annotateImageBtn = document.getElementById("annotateImageBtn");
const qualityBanner = document.getElementById("qualityBanner");
const redactMode = document.getElementById("redactMode");
const redactImageBtn = document.getElementById("redactImageBtn");
const downloadRedactedBtn = document.getElementById("downloadRedactedBtn");
const videoInput = document.getElementById("videoInput");
const videoSpeedSelect = document.getElementById("videoSpeedSelect");
const playTrackVideoBtn = document.getElementById("playTrackVideoBtn");
const pauseVideoBtn = document.getElementById("pauseVideoBtn");
const restartVideoBtn = document.getElementById("restartVideoBtn");
const videoSeekBar = document.getElementById("videoSeekBar");
const videoTimeLabel = document.getElementById("videoTimeLabel");
const maxVideoFramesInput = document.getElementById("maxVideoFrames");
const scanVideoBtn = document.getElementById("scanVideoBtn");
const hiddenVideo = document.getElementById("hiddenVideo");
const webcamVideo = document.getElementById("webcamVideo");
const camIntervalMs = document.getElementById("camIntervalMs");
const startCamBtn = document.getElementById("startCamBtn");
const captureCamBtn = document.getElementById("captureCamBtn");
const autoCamBtn = document.getElementById("autoCamBtn");
const stopCamBtn = document.getElementById("stopCamBtn");
const previewCanvas = document.getElementById("previewCanvas");
const canvasPlaceholder = document.getElementById("canvasPlaceholder");
const ctx = previewCanvas.getContext("2d");
const wlAlertBanner = document.getElementById("wlAlertBanner");
const statusMsg = document.getElementById("statusMsg");
const platesContainer = document.getElementById("platesContainer");
const rawJson = document.getElementById("rawJson");
const wlPlate = document.getElementById("wlPlate");
const wlCategory = document.getElementById("wlCategory");
const wlNote = document.getElementById("wlNote");
const addWlBtn = document.getElementById("addWlBtn");
const refreshWlBtn = document.getElementById("refreshWlBtn");
const wlList = document.getElementById("wlList");
const validatorPlateInput = document.getElementById("validatorPlateInput");
const validatePlateBtn = document.getElementById("validatePlateBtn");
const detectCountryBtn = document.getElementById("detectCountryBtn");
const validatorResult = document.getElementById("validatorResult");
const exportAuditCsvBtn = document.getElementById("exportAuditCsvBtn");
const downloadServerCsvBtn = document.getElementById("downloadServerCsvBtn");
const pruneAuditBtn = document.getElementById("pruneAuditBtn");
const auditSummaryStrip = document.getElementById("auditSummaryStrip");
const auditSearchPlate = document.getElementById("auditSearchPlate");
const searchAuditBtn = document.getElementById("searchAuditBtn");
const clearAuditSearchBtn = document.getElementById("clearAuditSearchBtn");
const auditList = document.getElementById("auditList");
const refreshAuditBtn = document.getElementById("refreshAuditBtn");
const refreshAlBtn = document.getElementById("refreshAlBtn");
const clearAlBtn = document.getElementById("clearAlBtn");
const alQueueSummary = document.getElementById("alQueueSummary");
const alQueueList = document.getElementById("alQueueList");
const erpSidebar = document.getElementById("erpSidebar");
const sidebarBackdrop = document.getElementById("sidebarBackdrop");
const sidebarToggleBtn = document.getElementById("sidebarToggleBtn");
const sidebarSearch = document.getElementById("sidebarSearch");
const topbarTitle = document.getElementById("topbarTitle");
const liveDateBadge = document.getElementById("liveDateBadge");
const fullscreenBtn = document.getElementById("fullscreenBtn");
const openManualEntryBtn = document.getElementById("openManualEntryBtn");
const manualBarrierBtn = document.getElementById("manualBarrierBtn");
const liveMovementsList = document.getElementById("liveMovementsList");
const refreshMovementsBtn = document.getElementById("refreshMovementsBtn");
const kpiParkingOccupancy = document.getElementById("kpiParkingOccupancy");
const kpiParkingRevenue = document.getElementById("kpiParkingRevenue");
const parkingPlateInput = document.getElementById("parkingPlateInput");
const parkingEntryBtn = document.getElementById("parkingEntryBtn");
const parkingExitBtn = document.getElementById("parkingExitBtn");
const parkingResultMsg = document.getElementById("parkingResultMsg");
const parkingOccupancyLabel = document.getElementById("parkingOccupancyLabel");
const parkingOccupancyFill = document.getElementById("parkingOccupancyFill");
const parkingRevenueTotal = document.getElementById("parkingRevenueTotal");
const parkingActiveList = document.getElementById("parkingActiveList");
const parkingClosedList = document.getElementById("parkingClosedList");
const refreshParkingBtn = document.getElementById("refreshParkingBtn");
const stageCardTitle = document.getElementById("stageCardTitle");
const wlCheckInput = document.getElementById("wlCheckInput");
const wlCheckBtn = document.getElementById("wlCheckBtn");
const wlCheckResult = document.getElementById("wlCheckResult");
const apiKeyInput = document.getElementById("apiKeyInput");
const saveApiKeyBtn = document.getElementById("saveApiKeyBtn");

let selectedImageFile = null;
let lastRedactedDataUrl = null;
let lastDetectedPlate = null;
let mediaStream = null;
let autoScanTimer = null;
let scanBusy = false;
let lastAuditRecords = [];
let videoObjectUrl = null;
let liveVideoPlaying = false;
let liveVideoRafId = null;
let liveVideoVfcId = null;
let liveSessionToken = 0;
let liveLastCapturedTime = -1;
let liveLastDetectTime = -1;
let liveInFlightRequests = 0;
let liveCaptureBusy = false;
let liveFrameQueue = [];
let liveDisplayedTimes = [];
let liveLastDetectMs = 0;
let liveLastPanelRenderTime = -1;
let liveLastKeyState = null;
let liveTrackNextId = 1;
let liveVideoTracks = [];
let liveWatchlistCheckedPlates = new Set();
const liveCaptureCanvas = document.createElement("canvas");
const liveCaptureCtx = liveCaptureCanvas.getContext("2d");

function closeMobileSidebar() {
  if (erpSidebar) erpSidebar.classList.remove("open");
  if (sidebarBackdrop) sidebarBackdrop.classList.add("hidden");
}

function activateSourceTab(tabId) {
  if (!tabId) return;
  document.querySelectorAll(".tab-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.tab === tabId);
  });
  document.querySelectorAll(".tab-panel").forEach((p) => {
    p.classList.toggle("hidden", p.id !== tabId);
  });
  if (tabId !== "videoTab") {
    stopLiveVideoPlayback();
  }
}

const STAGE_TITLES_BY_NAV = {
  dashboard: "Kamera_1 · Canlı Optik Sahne",
  image: "Görsel Tarama · Araç Fotoğrafı Analizi",
  video: "Kamera & Video Takip · 30 FPS Akış",
  camera: "Webcam Kapısı · Canlı Kamera Akışı",
};

function switchWorkspaceView(navKey, viewId, tabId, titleText) {
  const activeNav = navKey || "dashboard";
  if (viewId) {
    document.querySelectorAll(".view-panel").forEach((p) => {
      p.classList.toggle("hidden", p.id !== viewId);
    });
    const heroNav = (activeNav === "image" || activeNav === "video" || activeNav === "camera")
      ? "dashboard"
      : activeNav;
    document.querySelectorAll(".view-nav-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.nav === heroNav);
    });
    document.querySelectorAll(".sidebar-link").forEach((b) => {
      b.classList.toggle("active", b.dataset.nav === activeNav);
    });
  }
  if (tabId) {
    activateSourceTab(tabId);
  }
  if (viewId === "scannerView" && stageCardTitle && STAGE_TITLES_BY_NAV[activeNav]) {
    stageCardTitle.textContent = STAGE_TITLES_BY_NAV[activeNav];
  }
  if (titleText && topbarTitle) {
    topbarTitle.textContent = titleText;
  }
  if (viewId === "parkingView") {
    loadParkingStatus();
  } else if (viewId === "operationsView") {
    loadAuditSummary();
    loadRecentAudit();
  } else if (viewId === "watchlistView") {
    loadWatchlist();
  } else if (viewId === "activeLearningView") {
    loadActiveLearningQueue();
  } else if (viewId === "toolsView") {
    loadRuntimeTelemetry();
  }
  closeMobileSidebar();
}

document.querySelectorAll(".view-nav-btn, .sidebar-link").forEach((btn) => {
  btn.addEventListener("click", () => {
    switchWorkspaceView(btn.dataset.nav, btn.dataset.view, btn.dataset.tab, btn.dataset.title);
  });
});

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const tabId = btn.dataset.tab;
    activateSourceTab(tabId);
    const navForTab = tabId === "videoTab"
      ? "video"
      : (tabId === "cameraTab" ? "camera" : "image");
    if (stageCardTitle && STAGE_TITLES_BY_NAV[navForTab]) {
      stageCardTitle.textContent = STAGE_TITLES_BY_NAV[navForTab];
    }
  });
});

if (sidebarToggleBtn) {
  sidebarToggleBtn.addEventListener("click", () => {
    if (erpSidebar) erpSidebar.classList.toggle("open");
    if (sidebarBackdrop) sidebarBackdrop.classList.toggle("hidden");
  });
}

if (sidebarBackdrop) {
  sidebarBackdrop.addEventListener("click", closeMobileSidebar);
}

if (sidebarSearch) {
  sidebarSearch.addEventListener("input", () => {
    const needle = (sidebarSearch.value || "").trim().toLowerCase();
    document.querySelectorAll(".sidebar-link").forEach((link) => {
      const text = (link.textContent || "").toLowerCase();
      link.classList.toggle("hidden", Boolean(needle) && !text.includes(needle));
    });
  });
}

if (fullscreenBtn) {
  fullscreenBtn.addEventListener("click", () => {
    if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(() => {});
    } else if (document.fullscreenElement && document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
  });
}

function updateLiveDateBadge() {
  if (!liveDateBadge) return;
  try {
    liveDateBadge.textContent = new Date().toLocaleDateString("tr-TR", {
      day: "2-digit",
      month: "long",
      year: "numeric",
      weekday: "long",
    });
  } catch (_err) {
    liveDateBadge.textContent = new Date().toISOString().slice(0, 10);
  }
}

async function checkReadiness() {
  try {
    const resp = await fetch("/readyz");
    const data = await resp.json();
    if (resp.ok && data.ready) {
      readyPill.textContent = "Models Ready";
      readyPill.className = "status-pill status-ok";
    } else {
      readyPill.textContent = "Models Not Loaded";
      readyPill.className = "status-pill status-warn";
    }
  } catch (_err) {
    readyPill.textContent = "Server Offline";
    readyPill.className = "status-pill status-warn";
  }
}

async function loadServiceInfo() {
  try {
    const resp = await fetch("/v1/info", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const info = await resp.json();
    runtimeInfoBadge.textContent =
      `Backend: ${info.inference_backend} | Audit: ${info.audit_storage_backend}`;
    kpiCountriesCount.textContent = `Countries: ${info.registered_countries_count}`;
  } catch (_err) {}
}

async function loadRuntimeTelemetry() {
  try {
    const [metricsResp, cacheResp] = await Promise.all([
      fetch("/v1/metrics/summary", { headers: getApiHeaders() }),
      fetch("/v1/cache/stats", { headers: getApiHeaders() }),
    ]);
    let reqText = "Requests: 0";
    if (metricsResp.ok) {
      const m = await metricsResp.json();
      reqText = `Requests: ${m.requests_total} | Errors: ${m.errors_total}`;
    }
    let cacheText = "Cache: disabled";
    if (cacheResp.ok) {
      const c = await cacheResp.json();
      if (c.enabled) {
        const pct = Math.round((c.hit_rate || 0) * 100);
        cacheText = `Cache: ${c.size}/${c.max_entries} (${pct}% hit)`;
        kpiCacheRate.textContent = `Cache hit: ${pct}%`;
      } else {
        kpiCacheRate.textContent = "Cache: disabled";
      }
    }
    runtimeMetricsStrip.textContent = `${reqText} | ${cacheText}`;
  } catch (_err) {}
}

function renderLiveMovements(records) {
  if (!liveMovementsList) return;
  const list = records || [];
  if (list.length === 0) {
    liveMovementsList.innerHTML = '<div class="meta">Henüz hareket kaydı yok.</div>';
    return;
  }
  liveMovementsList.innerHTML = list
    .slice()
    .reverse()
    .slice(0, 12)
    .map((rec) => {
      const plates = rec.plate_texts || [];
      const primaryPlate = plates[0] || "";
      const displayPlate = escapeHtml(plates.join(", ") || "(tespit yok)");
      const safeCountry = escapeHtml(rec.country_code || "TR");
      const ms = escapeHtml(Number(rec.latency_ms || 0).toFixed(1));
      const ts = rec.timestamp_epoch_ms
        ? new Date(rec.timestamp_epoch_ms).toLocaleTimeString("tr-TR")
        : "--:--:--";
      const safeTs = escapeHtml(ts);
      const parkBtn = primaryPlate
        ? `<button type="button" class="mini-action-btn" data-park-plate="${escapeHtml(primaryPlate)}" data-park-country="${safeCountry}">Giriş</button>`
        : "";
      return (
        `<div class="movement-row">`
        + `<div class="movement-info">`
        + `<span class="movement-plate">${displayPlate}</span>`
        + `<span class="movement-sub">${safeTs} &middot; ${safeCountry} &middot; ${ms} ms</span>`
        + `</div>`
        + `<div class="movement-actions">${parkBtn}</div>`
        + `</div>`
      );
    })
    .join("");
}

function renderAuditRecords(records) {
  lastAuditRecords = records || [];
  renderLiveMovements(lastAuditRecords);
  if (lastAuditRecords.length === 0) {
    auditList.textContent = "No matching scans recorded.";
    return;
  }
  auditList.innerHTML = lastAuditRecords
    .slice()
    .reverse()
    .map((rec) => {
      const text = escapeHtml((rec.plate_texts || []).join(", ") || "(none)");
      const country = escapeHtml(rec.country_code || "");
      const ms = escapeHtml(Number(rec.latency_ms || 0).toFixed(1));
      const cachedFlag = escapeHtml(Boolean(rec.cached));
      return (
        `<div class="audit-item"><span><strong>${text}</strong>`
        + ` | ${country}</span>`
        + `<span class="meta">${ms} ms | cached: ${cachedFlag}</span></div>`
      );
    })
    .join("");
}

async function loadAuditSummary() {
  try {
    const resp = await fetch("/v1/audit/summary", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const avgMs = (data.mean_latency_ms || 0).toFixed(1);
    auditSummaryStrip.textContent =
      `Total: ${data.total_records} | Unique: ${data.unique_plates}`
      + ` | Avg latency: ${avgMs} ms`;
    kpiTotalScans.textContent = String(data.total_records || 0);
    kpiUniquePlates.textContent = `${data.unique_plates || 0} unique plates`;
    kpiAvgLatency.textContent = `${avgMs} ms`;
  } catch (_err) {}
}

async function loadRecentAudit() {
  try {
    const resp = await fetch("/v1/audit/recent?limit=10", { headers: getApiHeaders() });
    if (!resp.ok) {
      auditList.textContent = "Audit history unavailable.";
      return;
    }
    const data = await resp.json();
    renderAuditRecords(data.records || []);
  } catch (_err) {
    auditList.textContent = "Failed to load audit records.";
  }
}

async function searchAuditScans() {
  const query = (auditSearchPlate.value || "").trim();
  if (!query) {
    await loadRecentAudit();
    return;
  }
  try {
    const encoded = encodeURIComponent(query);
    const resp = await fetch(`/v1/audit/search?plate=${encoded}&limit=20`, {
      headers: getApiHeaders(),
    });
    if (!resp.ok) {
      auditList.textContent = "Audit search failed.";
      return;
    }
    const data = await resp.json();
    renderAuditRecords(data.records || []);
  } catch (_err) {
    auditList.textContent = "Audit search failed.";
  }
}

async function loadWatchlist() {
  try {
    const resp = await fetch("/v1/watchlist/entries", { headers: getApiHeaders() });
    if (!resp.ok) {
      wlList.textContent = "Watchlist unavailable.";
      return;
    }
    const data = await resp.json();
    const entries = data.entries || [];
    kpiWatchlistCount.textContent = String(entries.length);
    if (entries.length === 0) {
      wlList.textContent = "No watchlist entries yet.";
      return;
    }
    wlList.innerHTML = entries
      .map((e) => {
        const noteText = e.note ? ` (${escapeHtml(e.note)})` : "";
        const safePlate = escapeHtml(e.plate_text);
        const safeCategory = escapeHtml(e.category);
        const safeCountry = escapeHtml(e.country_code);
        return (
          `<div class="audit-item">`
          + `<span><strong>${safePlate}</strong>`
          + `<span class="cat-pill cat-${safeCategory}">${safeCategory}</span>`
          + ` ${safeCountry}${noteText}</span>`
          + `<button type="button" class="secondary wl-remove-btn"`
          + ` data-plate="${safePlate}" data-country="${safeCountry}">Remove</button></div>`
        );
      })
      .join("");
  } catch (_err) {
    wlList.textContent = "Failed to load watchlist.";
  }
}

wlList.addEventListener("click", async (event) => {
  const btn = event.target.closest(".wl-remove-btn");
  if (!btn) return;
  const plateEnc = encodeURIComponent(btn.dataset.plate || "");
  const countryEnc = encodeURIComponent(btn.dataset.country || "TR");
  await fetch(`/v1/watchlist/entry?plate_text=${plateEnc}&country_code=${countryEnc}`, {
    method: "DELETE",
    headers: getApiHeaders(),
  });
  await loadWatchlist();
});

async function checkWatchlistMatches(plates) {
  wlAlertBanner.classList.add("hidden");
  wlAlertBanner.textContent = "";
  if (!plates || plates.length === 0) return;
  const alerts = [];
  for (const p of plates) {
    try {
      const resp = await fetch("/v1/watchlist/check", {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          plate_text: p.plate_text,
          country_code: p.country_code || "TR",
        }),
      });
      if (resp.ok) {
        const data = await resp.json();
        if (data.matched) {
          const cats = (data.matches || []).map((m) => m.entry.category).join(", ");
          alerts.push(`${p.plate_text} [${cats}]`);
        }
      }
    } catch (_err) {}
  }
  if (alerts.length > 0) {
    wlAlertBanner.textContent = `WATCHLIST ALERT: ${alerts.join(" | ")}`;
    wlAlertBanner.classList.remove("hidden");
  }
}

function drawImageWithDetections(imgSource, plates) {
  canvasPlaceholder.classList.add("hidden");
  const width = imgSource.videoWidth || imgSource.naturalWidth || imgSource.width || 640;
  const height = imgSource.videoHeight || imgSource.naturalHeight || imgSource.height || 360;
  previewCanvas.width = width;
  previewCanvas.height = height;
  ctx.clearRect(0, 0, width, height);
  ctx.drawImage(imgSource, 0, 0, width, height);
  if (!plates) return;
  ctx.lineWidth = Math.max(2, Math.round(width / 220));
  ctx.font = `bold ${Math.max(14, Math.round(width / 34))}px sans-serif`;
  plates.forEach((p) => {
    const b = p.bbox;
    ctx.strokeStyle = "#22c55e";
    ctx.strokeRect(b.x_min, b.y_min, b.x_max - b.x_min, b.y_max - b.y_min);
    const label = `${p.plate_text} (${Math.round(p.combined_confidence * 100)}%)`;
    const textWidth = ctx.measureText(label).width + 10;
    const labelY = Math.max(20, b.y_min - 6);
    ctx.fillStyle = "rgba(15, 23, 42, 0.92)";
    ctx.fillRect(b.x_min, labelY - 20, textWidth, 24);
    ctx.fillStyle = "#ffffff";
    ctx.fillText(label, b.x_min + 5, labelY - 3);
  });
}

function renderImageResult(data, imgSource) {
  drawImageWithDetections(imgSource, data.plates || []);
  rawJson.textContent = JSON.stringify(data, null, 2);
  const plates = data.plates || [];
  lastDetectedPlate = plates.length > 0 ? plates[0] : null;
  const ms = data.latency_ms.toFixed(2);
  scanSummaryPill.textContent = `${plates.length} plate(s) | ${ms} ms`;
  statusMsg.textContent = `Detected ${plates.length} plate(s) in ${ms} ms.`;
  if (plates.length === 0) {
    platesContainer.innerHTML = '<div class="meta">No plates detected above threshold.</div>';
    return;
  }
  platesContainer.innerHTML = plates.map((p) => {
    const pct = Math.min(100, Math.max(0, Math.round(p.combined_confidence * 100)));
    const code = escapeHtml(p.country_code || "TR");
    const safePlateText = escapeHtml(p.plate_text);
    const safeRawText = escapeHtml(p.raw_text);
    const validClass = p.is_valid_format ? "valid-ok" : "valid-warn";
    const validLabel = p.is_valid_format ? "VALID" : "REVIEW";
    return `
    <div class="plate-card">
      <div>
        <div class="plate-visual">
          <span class="plate-eu-band">${code}</span>
          <span class="plate-number">${safePlateText}</span>
        </div>
        <div class="meta">
          Raw: ${safeRawText}
          <span class="valid-pill ${validClass}">${validLabel}</span>
        </div>
      </div>
      <div style="text-align:right;">
        <span class="badge">${pct}%</span>
        <div class="conf-track"><div class="conf-fill" style="width:${pct}%"></div></div>
      </div>
    </div>
  `;
  }).join("");
}

function renderVideoResult(data) {
  rawJson.textContent = JSON.stringify(data, null, 2);
  const tracks = data.final_tracks || [];
  scanSummaryPill.textContent = `${tracks.length} track(s)`;
  statusMsg.textContent =
    `Processed ${data.frames_processed} frames, tracked ${data.unique_tracks} plate(s).`;
  if (tracks.length === 0) {
    platesContainer.innerHTML = '<div class="meta">No stabilized plate tracks found.</div>';
    return;
  }
  platesContainer.innerHTML = tracks.map((t) => {
    const pct = Math.min(100, Math.max(0, Math.round(t.consensus_confidence * 100)));
    const safeTrackId = escapeHtml(t.track_id);
    const safeConsensusText = escapeHtml(t.consensus_text);
    const safeVotes = escapeHtml(t.vote_count);
    const safeAgreement = Math.round((t.agreement_ratio || 0) * 100);
    return `
    <div class="plate-card">
      <div>
        <div class="plate-visual">
          <span class="plate-eu-band">#${safeTrackId}</span>
          <span class="plate-number">${safeConsensusText}</span>
        </div>
        <div class="meta">
          Votes: ${safeVotes} | Agreement: ${safeAgreement}%
        </div>
      </div>
      <div style="text-align:right;">
        <span class="badge">${pct}%</span>
        <div class="conf-track"><div class="conf-fill" style="width:${pct}%"></div></div>
      </div>
    </div>
  `;
  }).join("");
}

function handleImageFile(file) {
  selectedImageFile = file;
  dropZoneSub.textContent = `Selected: ${file.name}`;
  statusMsg.textContent = `Selected image: ${file.name}. Click Scan Selected Image.`;
  const reader = new FileReader();
  reader.onload = () => {
    const img = new Image();
    img.onload = () => drawImageWithDetections(img, []);
    img.onerror = () => {
      statusMsg.textContent = `Unable to preview selected image: ${file.name}`;
    };
    img.src = reader.result;
  };
  reader.readAsDataURL(file);
}

imageInput.addEventListener("click", (e) => e.stopPropagation());
dropZone.addEventListener("click", (e) => {
  if (e.target !== imageInput) {
    imageInput.value = "";
    imageInput.click();
  }
});
dropZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropZone.classList.add("dragover");
});
dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropZone.classList.remove("dragover");
  if (e.dataTransfer.files.length > 0) handleImageFile(e.dataTransfer.files[0]);
});
imageInput.addEventListener("change", () => {
  if (imageInput.files.length > 0) handleImageFile(imageInput.files[0]);
});

async function sendBase64Predict(imageBase64, mimeType, imgSource) {
  statusMsg.textContent = "Scanning image...";
  const country = countrySelect.value ? countrySelect.value : null;
  const resp = await fetch("/v1/predict", {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      image_base64: imageBase64,
      mime_type: mimeType,
      country_code: country,
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    statusMsg.textContent = `Error ${resp.status}: ${data.message || "Scan failed"}`;
    rawJson.textContent = JSON.stringify(data, null, 2);
    return;
  }
  renderImageResult(data, imgSource);
  await checkWatchlistMatches(data.plates || []);
  loadAuditSummary();
  loadRecentAudit();
  loadActiveLearningQueue();
  loadRuntimeTelemetry();
}

async function readSelectedImagePayload() {
  const allowed = ["image/png", "image/jpeg", "image/webp"];
  const dataUrl = await new Promise((resolve) => {
    const r = new FileReader();
    r.onload = () => resolve(r.result);
    r.readAsDataURL(selectedImageFile);
  });
  const img = await new Promise((resolve) => {
    const i = new Image();
    i.onload = () => resolve(i);
    i.src = dataUrl;
  });
  let mime = allowed.includes(selectedImageFile.type) ? selectedImageFile.type : "image/png";
  let base64Payload = String(dataUrl).split(",")[1];
  if (!allowed.includes(selectedImageFile.type)) {
    const temp = document.createElement("canvas");
    temp.width = img.naturalWidth;
    temp.height = img.naturalHeight;
    temp.getContext("2d").drawImage(img, 0, 0);
    base64Payload = temp.toDataURL("image/png").split(",")[1];
    mime = "image/png";
  }
  return { base64Payload, mime, img };
}

scanImageBtn.addEventListener("click", async () => {
  if (!selectedImageFile) {
    statusMsg.textContent = "Please choose an image file first.";
    return;
  }
  const { base64Payload, mime, img } = await readSelectedImagePayload();
  await sendBase64Predict(base64Payload, mime, img);
});

redactImageBtn.addEventListener("click", async () => {
  if (!selectedImageFile) {
    statusMsg.textContent = "Please choose an image file first.";
    return;
  }
  statusMsg.textContent = "Redacting plates...";
  const { base64Payload, mime } = await readSelectedImagePayload();
  const country = countrySelect.value ? countrySelect.value : null;
  const resp = await fetch("/v1/privacy/redact", {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      image_base64: base64Payload,
      mime_type: mime,
      country_code: country,
      mode: redactMode.value,
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    statusMsg.textContent = `Error ${resp.status}: ${data.message || "Redaction failed"}`;
    rawJson.textContent = JSON.stringify(data, null, 2);
    return;
  }
  lastRedactedDataUrl = `data:image/png;base64,${data.redacted_image_base64}`;
  const redactedImg = await new Promise((resolve) => {
    const i = new Image();
    i.onload = () => resolve(i);
    i.src = lastRedactedDataUrl;
  });
  canvasPlaceholder.classList.add("hidden");
  previewCanvas.width = redactedImg.naturalWidth;
  previewCanvas.height = redactedImg.naturalHeight;
  ctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
  ctx.drawImage(redactedImg, 0, 0);
  rawJson.textContent = JSON.stringify(
    { ...data, redacted_image_base64: "(base64 png omitted)" },
    null,
    2
  );
  statusMsg.textContent = `Redacted ${data.redacted_count} plate(s) (${data.mode}).`;
  downloadRedactedBtn.classList.remove("hidden");
});

downloadRedactedBtn.addEventListener("click", () => {
  if (!lastRedactedDataUrl) return;
  const a = document.createElement("a");
  a.href = lastRedactedDataUrl;
  a.download = "redacted_plate.png";
  a.click();
});

function formatVideoTime(sec) {
  if (!Number.isFinite(sec) || sec < 0) return "00:00";
  const total = Math.floor(sec);
  const mins = String(Math.floor(total / 60)).padStart(2, "0");
  const secs = String(total % 60).padStart(2, "0");
  return `${mins}:${secs}`;
}

function updateVideoSeekReadout() {
  const cur = hiddenVideo.currentTime || 0;
  const dur = Number.isFinite(hiddenVideo.duration) ? hiddenVideo.duration : 0;
  videoTimeLabel.textContent = `${formatVideoTime(cur)} / ${formatVideoTime(dur)}`;
  if (dur > 0) {
    videoSeekBar.value = String(Math.round((cur / dur) * 1000));
  }
}

function boxIoU(a, b) {
  const ix1 = Math.max(a.x_min, b.x_min);
  const iy1 = Math.max(a.y_min, b.y_min);
  const ix2 = Math.min(a.x_max, b.x_max);
  const iy2 = Math.min(a.y_max, b.y_max);
  const iw = Math.max(0, ix2 - ix1);
  const ih = Math.max(0, iy2 - iy1);
  const inter = iw * ih;
  if (inter <= 0) return 0;
  const areaA = Math.max(1, (a.x_max - a.x_min) * (a.y_max - a.y_min));
  const areaB = Math.max(1, (b.x_max - b.x_min) * (b.y_max - b.y_min));
  return inter / (areaA + areaB - inter);
}

function isNearPlateText(a, b) {
  if (!a || !b) return false;
  if (a === b) return true;
  if (a.length !== b.length || a.length < 5) return false;
  let diffs = 0;
  for (let i = 0; i < a.length; i++) {
    if (a[i] !== b[i]) diffs += 1;
    if (diffs > 1) return false;
  }
  return diffs <= 1;
}

function seekHiddenVideo(targetTime) {
  if (Math.abs((hiddenVideo.currentTime || 0) - targetTime) < 0.004) {
    return Promise.resolve();
  }
  return new Promise((resolve) => {
    let settled = false;
    const finish = () => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve();
    };
    const timer = setTimeout(finish, 600);
    hiddenVideo.addEventListener("seeked", finish, { once: true });
    hiddenVideo.currentTime = targetTime;
  });
}

function canvasToJpegBlob(canvas, quality) {
  return new Promise((resolve) => {
    canvas.toBlob((blob) => resolve(blob), "image/jpeg", quality);
  });
}

function drawFrameSyncedOverlays(overlays, vw, vh) {
  const baseWidth = Math.max(3, Math.round(vw / 240));
  const fontSize = Math.max(15, Math.round(vw / 34));
  ctx.font = `bold ${fontSize}px sans-serif`;
  for (const item of overlays) {
    const bx = item.bbox.x_min;
    const by = item.bbox.y_min;
    const bw = item.bbox.x_max - item.bbox.x_min;
    const bh = item.bbox.y_max - item.bbox.y_min;
    ctx.save();
    ctx.lineWidth = baseWidth;
    ctx.strokeStyle = "#22c55e";
    ctx.strokeRect(bx, by, bw, bh);
    const cLen = Math.max(8, Math.min(20, bw * 0.18));
    ctx.lineWidth = Math.max(4, Math.round(vw / 180));
    ctx.beginPath();
    ctx.moveTo(bx, by + cLen);
    ctx.lineTo(bx, by);
    ctx.lineTo(bx + cLen, by);
    ctx.moveTo(bx + bw - cLen, by);
    ctx.lineTo(bx + bw, by);
    ctx.lineTo(bx + bw, by + cLen);
    ctx.moveTo(bx, by + bh - cLen);
    ctx.lineTo(bx, by + bh);
    ctx.lineTo(bx + cLen, by + bh);
    ctx.moveTo(bx + bw - cLen, by + bh);
    ctx.lineTo(bx + bw, by + bh);
    ctx.lineTo(bx + bw, by + bh - cLen);
    ctx.stroke();
    const pct = Math.round(item.confidence * 100);
    const label = `${item.text} (${pct}%)`;
    const boxH = fontSize + 10;
    const textW = ctx.measureText(label).width + 18;
    const labelY = by > boxH + 6 ? by - boxH - 4 : by + bh + 4;
    ctx.fillStyle = "rgba(15, 23, 42, 0.92)";
    ctx.fillRect(bx, labelY, textW, boxH);
    ctx.fillStyle = "#22c55e";
    ctx.fillRect(bx, labelY, 5, boxH);
    ctx.fillStyle = "#ffffff";
    ctx.fillText(label, bx + 11, labelY + fontSize + 1);
    ctx.restore();
  }
}

function renderLiveVideoDetections(currentVideoTime) {
  const dedupByPlate = new Map();
  for (const t of liveVideoTracks) {
    if (!t.confirmed) continue;
    const existing = dedupByPlate.get(t.consensusText);
    if (
      !existing
      || t.totalVotes > existing.totalVotes
      || (t.totalVotes === existing.totalVotes && t.lastVideoTime > existing.lastVideoTime)
    ) {
      dedupByPlate.set(t.consensusText, t);
    }
  }
  const confirmedList = Array.from(dedupByPlate.values());
  const activeCount = confirmedList.filter(
    (t) => Math.abs(currentVideoTime - t.lastVideoTime) <= 0.6
  ).length;
  scanSummaryPill.textContent = `${confirmedList.length} detected | ${activeCount} active`;
  if (confirmedList.length === 0) {
    platesContainer.innerHTML =
      '<div class="meta">Scanning video frames for confirmed plates...</div>';
    return;
  }
  const ordered = confirmedList
    .slice()
    .sort((a, b) => b.lastVideoTime - a.lastVideoTime);
  platesContainer.innerHTML = ordered
    .map((t) => {
      const pct = Math.min(100, Math.max(0, Math.round(t.consensusConf * 100)));
      const isActive = Math.abs(currentVideoTime - t.lastVideoTime) <= 0.6;
      const cardCls = isActive ? "plate-card plate-card-live" : "plate-card";
      const validCls = t.isValidFormat ? "valid-ok" : "valid-warn";
      const validTxt = t.isValidFormat ? "VALID" : "REVIEW";
      const liveBadge = isActive ? '<span class="tracking-badge">TRACKING</span>' : "";
      const timeStamp = escapeHtml(formatVideoTime(t.lastVideoTime));
      const safeCountry = escapeHtml(t.countryCode || "TR");
      const safeText = escapeHtml(t.consensusText);
      const safeVotes = escapeHtml(t.totalVotes);
      return `
      <div class="${cardCls}">
        <div>
          <div style="margin-bottom:6px;">
            <span class="detected-badge">DETECTED</span>
            ${liveBadge}
            <span class="meta" style="margin-left:6px;">@ ${timeStamp}</span>
          </div>
          <div class="plate-visual">
            <span class="plate-eu-band">${safeCountry}</span>
            <span class="plate-number">${safeText}</span>
          </div>
          <div class="meta">
            ${safeVotes} frames
            <span class="valid-pill ${validCls}">${validTxt}</span>
          </div>
        </div>
        <div style="text-align:right;">
          <span class="badge">${pct}%</span>
          <div class="conf-track"><div class="conf-fill" style="width:${pct}%"></div></div>
        </div>
      </div>
    `;
    })
    .join("");
}

function matchAndUpdateLiveTracks(plates, scaleX, scaleY, currentVideoTime) {
  const usedTrackIds = new Set();
  const frameOverlays = [];
  const selectedCountry = (countrySelect.value || "").trim();
  for (const p of plates) {
    const sb = {
      x_min: p.bbox.x_min * scaleX,
      y_min: p.bbox.y_min * scaleY,
      x_max: p.bbox.x_max * scaleX,
      y_max: p.bbox.y_max * scaleY,
    };
    const area = Math.max(1, (sb.x_max - sb.x_min) * (sb.y_max - sb.y_min));
    const cx = (sb.x_min + sb.x_max) * 0.5;
    const cy = (sb.y_min + sb.y_max) * 0.5;
    const diagDet = Math.hypot(sb.x_max - sb.x_min, sb.y_max - sb.y_min);

    let bestTrack = null;
    let bestScore = 0;
    for (const t of liveVideoTracks) {
      if (usedTrackIds.has(t.id)) continue;
      const timeDelta = Math.abs(currentVideoTime - t.lastVideoTime);
      if (timeDelta > 8.0) continue;
      const dtSec = Math.max(0.01, currentVideoTime - t.lastVideoTime);
      const predBox = {
        x_min: t.bbox.x_min + t.vx * dtSec,
        y_min: t.bbox.y_min + t.vy * dtSec,
        x_max: t.bbox.x_max + t.vx * dtSec,
        y_max: t.bbox.y_max + t.vy * dtSec,
      };
      const iou = boxIoU(predBox, sb);
      const pcx = (predBox.x_min + predBox.x_max) * 0.5;
      const pcy = (predBox.y_min + predBox.y_max) * 0.5;
      const dist = Math.hypot(cx - pcx, cy - pcy);
      const diagTrack = Math.hypot(
        t.bbox.x_max - t.bbox.x_min,
        t.bbox.y_max - t.bbox.y_min
      );
      const avgDiag = Math.max(1, (diagDet + diagTrack) * 0.5);
      const distRatio = dist / avgDiag;
      const tArea = Math.max(
        1,
        (t.bbox.x_max - t.bbox.x_min) * (t.bbox.y_max - t.bbox.y_min)
      );
      const areaRatio = Math.max(area, tArea) / Math.min(area, tArea);

      let score = 0;
      if (isNearPlateText(t.consensusText, p.plate_text)) {
        score = iou >= 0.15 ? 1.5 + iou : 1.25;
      } else if (timeDelta <= 1.5) {
        if (iou >= 0.15) {
          score = 1.0 + iou;
        } else if (distRatio <= 2.5 && areaRatio <= 4.5) {
          score = Math.max(0.05, 0.9 - distRatio / 3.2);
        }
      }
      if (score > bestScore) {
        bestScore = score;
        bestTrack = t;
      }
    }

    if (bestTrack === null) {
      bestTrack = {
        id: liveTrackNextId++,
        bbox: sb,
        vx: 0,
        vy: 0,
        votesByText: {},
        totalVotes: 0,
        consensusText: p.plate_text,
        consensusConf: p.combined_confidence,
        isValidFormat: Boolean(p.is_valid_format),
        countryCode: p.country_code || "TR",
        confirmed: false,
        lastVideoTime: currentVideoTime,
      };
      liveVideoTracks.push(bestTrack);
    } else {
      const dtSec = Math.max(0.03, Math.abs(currentVideoTime - bestTrack.lastVideoTime));
      const prevCx = (bestTrack.bbox.x_min + bestTrack.bbox.x_max) * 0.5;
      const prevCy = (bestTrack.bbox.y_min + bestTrack.bbox.y_max) * 0.5;
      const instVx = (cx - prevCx) / dtSec;
      const instVy = (cy - prevCy) / dtSec;
      bestTrack.vx = 0.6 * instVx + 0.4 * bestTrack.vx;
      bestTrack.vy = 0.6 * instVy + 0.4 * bestTrack.vy;
      bestTrack.bbox = sb;
      bestTrack.lastVideoTime = currentVideoTime;
    }
    usedTrackIds.add(bestTrack.id);

    const areaWeight = Math.min(4.0, Math.max(0.5, Math.sqrt(area) / 40.0));
    const validBonus = p.is_valid_format ? 2.2 : 1.0;
    const voteWeight = Math.max(1e-4, p.combined_confidence) * validBonus * areaWeight;
    const existing = bestTrack.votesByText[p.plate_text] || {
      score: 0,
      confSum: 0,
      count: 0,
      isValid: Boolean(p.is_valid_format),
      country: p.country_code || "TR",
    };
    existing.score += voteWeight;
    existing.confSum += p.combined_confidence;
    existing.count += 1;
    existing.isValid = Boolean(p.is_valid_format);
    existing.country = p.country_code || existing.country;
    bestTrack.votesByText[p.plate_text] = existing;
    bestTrack.totalVotes += 1;

    let winnerText = bestTrack.consensusText;
    let winnerEntry = existing;
    let bestVoteScore = -1;
    for (const [txt, entry] of Object.entries(bestTrack.votesByText)) {
      if (entry.score > bestVoteScore) {
        bestVoteScore = entry.score;
        winnerText = txt;
        winnerEntry = entry;
      }
    }
    bestTrack.consensusText = winnerText;
    bestTrack.consensusConf = Math.min(
      1,
      Math.max(0, winnerEntry.confSum / Math.max(1, winnerEntry.count))
    );
    bestTrack.isValidFormat = winnerEntry.isValid;
    bestTrack.countryCode = winnerEntry.country;
    if (bestTrack.consensusText.length >= 5) {
      if (selectedCountry !== "") {
        if (
          (
            bestTrack.isValidFormat
            && bestTrack.consensusConf >= 0.55
            && bestTrack.totalVotes >= 2
          )
          || (
            bestTrack.isValidFormat
            && bestTrack.consensusConf >= 0.78
            && bestTrack.consensusText.length >= 6
          )
        ) {
          bestTrack.confirmed = true;
        }
      } else if (
        (bestTrack.isValidFormat && bestTrack.consensusConf >= 0.55)
        || (
          bestTrack.consensusText.length >= 6
          && bestTrack.totalVotes >= 2
          && bestTrack.consensusConf >= 0.78
        )
      ) {
        bestTrack.confirmed = true;
      }
    }

    if (bestTrack.isValidFormat || bestTrack.consensusText.length >= 5) {
      frameOverlays.push({
        trackId: bestTrack.id,
        bbox: sb,
        text: bestTrack.consensusText,
        confidence: bestTrack.consensusConf,
        isValid: bestTrack.isValidFormat,
      });
    }
  }

  const newlyConfirmed = liveVideoTracks.filter(
    (t) => t.confirmed && !liveWatchlistCheckedPlates.has(t.consensusText)
  );
  if (newlyConfirmed.length > 0) {
    newlyConfirmed.forEach((t) => liveWatchlistCheckedPlates.add(t.consensusText));
    checkWatchlistMatches(
      newlyConfirmed.map((t) => ({
        plate_text: t.consensusText,
        country_code: t.countryCode,
      }))
    );
  }
  return frameOverlays;
}

function drawCurrentVideoFrameWithOverlay() {
  const vw = hiddenVideo.videoWidth;
  const vh = hiddenVideo.videoHeight;
  if (!vw || !vh) return;
  canvasPlaceholder.classList.add("hidden");
  if (previewCanvas.width !== vw || previewCanvas.height !== vh) {
    previewCanvas.width = vw;
    previewCanvas.height = vh;
  }
  ctx.drawImage(hiddenVideo, 0, 0, vw, vh);
  updateVideoSeekReadout();
}

function parseVideoEngineConfig() {
  const parts = (videoSpeedSelect.value || "fast:10").split(":");
  const fastMode = parts[0] !== "hq";
  const detectHz = Math.max(2, parseInt(parts[1] || "10", 10) || 10);
  return {
    fastMode,
    detectHz,
    detectGapSec: 1.0 / detectHz,
    minFrameGapSec: 0.028,
    bufferDelaySec: fastMode ? 0.18 : 0.36,
    maxDisplayWidth: 1280,
    maxCaptureWidth: fastMode ? 640 : 1024,
    jpegQuality: fastMode ? 0.72 : 0.84,
  };
}

function interpolateOverlays(prevOverlays, nextOverlays, alpha) {
  const t = Math.min(1, Math.max(0, alpha));
  const prevList = prevOverlays || [];
  const nextList = nextOverlays || [];
  if (nextList.length === 0) {
    return t < 0.55 ? prevList : [];
  }
  if (prevList.length === 0) {
    return t > 0.35 ? nextList : [];
  }
  const nextById = new Map(nextList.map((item) => [item.trackId, item]));
  const out = [];
  const seenNext = new Set();
  for (const a of prevList) {
    const b = nextById.get(a.trackId);
    if (b) {
      seenNext.add(b.trackId);
      out.push({
        trackId: b.trackId,
        bbox: {
          x_min: a.bbox.x_min + (b.bbox.x_min - a.bbox.x_min) * t,
          y_min: a.bbox.y_min + (b.bbox.y_min - a.bbox.y_min) * t,
          x_max: a.bbox.x_max + (b.bbox.x_max - a.bbox.x_max) * t,
          y_max: a.bbox.y_max + (b.bbox.y_max - a.bbox.y_max) * t,
        },
        text: b.text,
        confidence: b.confidence,
        isValid: b.isValid,
      });
    } else if (t < 0.55) {
      out.push(a);
    }
  }
  if (t > 0.45) {
    for (const b of nextList) {
      if (!seenNext.has(b.trackId)) {
        out.push(b);
      }
    }
  }
  return out;
}

async function snapshotVideoFrameBitmap(dispW, dispH) {
  if (typeof createImageBitmap === "function") {
    try {
      return await createImageBitmap(hiddenVideo, {
        resizeWidth: dispW,
        resizeHeight: dispH,
        resizeQuality: "medium",
      });
    } catch (_err) {}
  }
  const snap = document.createElement("canvas");
  snap.width = dispW;
  snap.height = dispH;
  snap.getContext("2d").drawImage(hiddenVideo, 0, 0, dispW, dispH);
  return snap;
}

function closeFrameBitmap(bitmap) {
  if (bitmap && typeof bitmap.close === "function") {
    bitmap.close();
  }
}

function pumpVideoInferenceQueue(sessionToken, fastMode) {
  while (liveVideoPlaying && sessionToken === liveSessionToken && liveInFlightRequests < 3) {
    const entry = liveFrameQueue.find((item) => item.isKey && !item.started);
    if (!entry) break;
    entry.started = true;
    liveInFlightRequests += 1;
    (async () => {
      const params = new URLSearchParams({
        fast_mode: fastMode ? "true" : "false",
        min_confidence: "0.45",
        min_detector_confidence: "0.38",
        min_plate_width: "28",
        min_plate_height: "10",
        min_plate_length: "5",
      });
      if (countrySelect.value) {
        params.set("country_code", countrySelect.value);
      }
      try {
        const resp = await fetch(`/v1/predict/frame?${params.toString()}`, {
          method: "POST",
          headers: getApiHeaders({ "Content-Type": "image/jpeg" }),
          body: entry.blob,
        });
        if (!liveVideoPlaying || sessionToken !== liveSessionToken) return;
        if (resp.status === 429) {
          await new Promise((resolve) => setTimeout(resolve, 200));
          entry.started = false;
          return;
        }
        if (resp.ok) {
          const data = await resp.json();
          entry.plates = data.plates || [];
          entry.latencyMs = data.latency_ms || 0;
          rawJson.textContent = JSON.stringify(data, null, 2);
        }
        entry.done = true;
      } catch (_err) {
        entry.done = true;
      } finally {
        liveInFlightRequests = Math.max(0, liveInFlightRequests - 1);
        if (liveVideoPlaying && sessionToken === liveSessionToken) {
          pumpVideoInferenceQueue(sessionToken, fastMode);
        }
      }
    })();
  }
}

async function captureVideoFrameForQueue(sessionToken, cfg) {
  if (!liveVideoPlaying || sessionToken !== liveSessionToken || liveCaptureBusy) return;
  if (hiddenVideo.readyState < 2) return;
  const vw = hiddenVideo.videoWidth;
  const vh = hiddenVideo.videoHeight;
  if (vw <= 1 || vh <= 1) return;
  const curTime = hiddenVideo.currentTime || 0;
  if (
    liveLastCapturedTime >= 0
    && Math.abs(curTime - liveLastCapturedTime) < cfg.minFrameGapSec
    && !hiddenVideo.ended
  ) {
    return;
  }
  if (liveFrameQueue.length >= 18) {
    const dropIdx = liveFrameQueue.findIndex(
      (item, idx) => idx > 0 && !item.isKey
    );
    if (dropIdx > 0) {
      const [dropped] = liveFrameQueue.splice(dropIdx, 1);
      closeFrameBitmap(dropped.bitmap);
    } else {
      return;
    }
  }
  liveCaptureBusy = true;
  try {
    const dispW = vw > cfg.maxDisplayWidth ? cfg.maxDisplayWidth : vw;
    const dispH = Math.max(2, Math.round((vh * dispW) / vw));
    const isKey = (
      liveLastDetectTime < 0
      || Math.abs(curTime - liveLastDetectTime) >= cfg.detectGapSec * 0.9
      || hiddenVideo.ended
    );
    if (isKey) {
      const infW = vw > cfg.maxCaptureWidth ? cfg.maxCaptureWidth : vw;
      const infH = Math.max(2, Math.round((vh * infW) / vw));
      if (liveCaptureCanvas.width !== infW || liveCaptureCanvas.height !== infH) {
        liveCaptureCanvas.width = infW;
        liveCaptureCanvas.height = infH;
      }
      liveCaptureCtx.drawImage(hiddenVideo, 0, 0, infW, infH);
      const [bitmap, blob] = await Promise.all([
        snapshotVideoFrameBitmap(dispW, dispH),
        canvasToJpegBlob(liveCaptureCanvas, cfg.jpegQuality),
      ]);
      if (!liveVideoPlaying || sessionToken !== liveSessionToken || !blob) {
        closeFrameBitmap(bitmap);
        return;
      }
      liveLastCapturedTime = curTime;
      liveLastDetectTime = curTime;
      liveFrameQueue.push({
        bitmap,
        videoTime: curTime,
        dispW,
        dispH,
        scaleX: dispW / infW,
        scaleY: dispH / infH,
        isKey: true,
        blob,
        started: false,
        done: false,
        plates: [],
        latencyMs: 0,
        overlays: null,
      });
      pumpVideoInferenceQueue(sessionToken, cfg.fastMode);
    } else {
      const bitmap = await snapshotVideoFrameBitmap(dispW, dispH);
      if (!liveVideoPlaying || sessionToken !== liveSessionToken) {
        closeFrameBitmap(bitmap);
        return;
      }
      liveLastCapturedTime = curTime;
      liveFrameQueue.push({
        bitmap,
        videoTime: curTime,
        dispW,
        dispH,
        isKey: false,
        done: true,
        overlays: null,
      });
    }
  } finally {
    liveCaptureBusy = false;
  }
}

function resolveNextKeyframeState() {
  const nextKey = liveFrameQueue.find((item) => item.isKey);
  if (!nextKey || !nextKey.done) return null;
  if (nextKey.overlays === null) {
    nextKey.overlays = matchAndUpdateLiveTracks(
      nextKey.plates,
      nextKey.scaleX,
      nextKey.scaleY,
      nextKey.videoTime
    );
    liveLastDetectMs = nextKey.latencyMs || liveLastDetectMs;
  }
  return nextKey;
}

async function runSyncedVideoPlayback(sessionToken) {
  const dur = Number.isFinite(hiddenVideo.duration) ? hiddenVideo.duration : 0;
  if (dur <= 0) {
    liveVideoPlaying = false;
    statusMsg.textContent = "Video duration unavailable.";
    return;
  }
  const cfg = parseVideoEngineConfig();
  hiddenVideo.playbackRate = cfg.fastMode ? 1.0 : 0.85;
  try {
    await hiddenVideo.play();
  } catch (_err) {
    liveVideoPlaying = false;
    statusMsg.textContent = "Unable to play selected video in browser.";
    return;
  }
  liveDisplayedTimes = [];

  if (typeof hiddenVideo.requestVideoFrameCallback === "function") {
    const onVideoFrame = () => {
      if (!liveVideoPlaying || sessionToken !== liveSessionToken) return;
      captureVideoFrameForQueue(sessionToken, cfg);
      if (!hiddenVideo.ended) {
        liveVideoVfcId = hiddenVideo.requestVideoFrameCallback(onVideoFrame);
      }
    };
    liveVideoVfcId = hiddenVideo.requestVideoFrameCallback(onVideoFrame);
  }

  const displayTick = (nowMs) => {
    if (!liveVideoPlaying || sessionToken !== liveSessionToken) return;
    captureVideoFrameForQueue(sessionToken, cfg);

    const nextKey = resolveNextKeyframeState();
    const targetDisplayTime = Math.max(0, (hiddenVideo.currentTime || 0) - cfg.bufferDelaySec);
    const head = liveFrameQueue[0];
    if (head) {
      const pendingKeyAhead = liveFrameQueue.find(
        (item) => item.isKey && !item.done && item.videoTime <= targetDisplayTime + 0.05
      );
      const dueByClock = head.videoTime <= targetDisplayTime || hiddenVideo.ended;
      const headReady = (
        head.done
        && (!pendingKeyAhead || liveFrameQueue.length > 14 || hiddenVideo.ended)
      );
      if (dueByClock && headReady) {
        const item = liveFrameQueue.shift();
        let frameOverlays = [];
        let refreshPanel = false;
        if (item.isKey) {
          if (item.overlays === null) {
            item.overlays = matchAndUpdateLiveTracks(
              item.plates,
              item.scaleX,
              item.scaleY,
              item.videoTime
            );
            liveLastDetectMs = item.latencyMs || liveLastDetectMs;
          }
          frameOverlays = item.overlays;
          liveLastKeyState = {
            videoTime: item.videoTime,
            overlays: item.overlays,
          };
          refreshPanel = true;
        } else if (liveLastKeyState && nextKey) {
          const span = Math.max(0.01, nextKey.videoTime - liveLastKeyState.videoTime);
          const alpha = (item.videoTime - liveLastKeyState.videoTime) / span;
          frameOverlays = interpolateOverlays(
            liveLastKeyState.overlays,
            nextKey.overlays,
            alpha
          );
        } else if (liveLastKeyState) {
          frameOverlays = liveLastKeyState.overlays;
        } else if (nextKey) {
          frameOverlays = nextKey.overlays;
        }

        canvasPlaceholder.classList.add("hidden");
        if (previewCanvas.width !== item.dispW || previewCanvas.height !== item.dispH) {
          previewCanvas.width = item.dispW;
          previewCanvas.height = item.dispH;
        }
        ctx.drawImage(item.bitmap, 0, 0, item.dispW, item.dispH);
        drawFrameSyncedOverlays(frameOverlays, item.dispW, item.dispH);
        closeFrameBitmap(item.bitmap);

        liveDisplayedTimes.push(nowMs);
        while (liveDisplayedTimes.length > 0 && nowMs - liveDisplayedTimes[0] > 1000) {
          liveDisplayedTimes.shift();
        }
        const fps = liveDisplayedTimes.length;
        videoTimeLabel.textContent =
          `${formatVideoTime(item.videoTime)} / ${formatVideoTime(dur)}`;
        videoSeekBar.value = String(Math.round((item.videoTime / dur) * 1000));
        if (refreshPanel || Math.abs(item.videoTime - liveLastPanelRenderTime) >= 0.15) {
          liveLastPanelRenderTime = item.videoTime;
          renderLiveVideoDetections(item.videoTime);
        }
        statusMsg.textContent =
          `Live ${fps.toFixed(1)} FPS | ${Math.round(liveLastDetectMs)} ms/detect`
          + ` | ${formatVideoTime(item.videoTime)} / ${formatVideoTime(dur)}`;
      }
    }

    if (
      hiddenVideo.ended
      && liveFrameQueue.length === 0
      && liveInFlightRequests === 0
      && !liveCaptureBusy
    ) {
      liveVideoPlaying = false;
      renderLiveVideoDetections(dur);
      const count = liveVideoTracks.filter((t) => t.confirmed).length;
      statusMsg.textContent = `Video completed (${count} confirmed plate(s)).`;
      loadRuntimeTelemetry();
      return;
    }
    liveVideoRafId = requestAnimationFrame(displayTick);
  };

  liveVideoRafId = requestAnimationFrame(displayTick);
}

function stopLiveVideoPlayback() {
  liveVideoPlaying = false;
  liveSessionToken += 1;
  liveInFlightRequests = 0;
  liveCaptureBusy = false;
  if (liveVideoRafId !== null) {
    cancelAnimationFrame(liveVideoRafId);
    liveVideoRafId = null;
  }
  if (
    liveVideoVfcId !== null
    && typeof hiddenVideo.cancelVideoFrameCallback === "function"
  ) {
    hiddenVideo.cancelVideoFrameCallback(liveVideoVfcId);
    liveVideoVfcId = null;
  }
  while (liveFrameQueue.length > 0) {
    const entry = liveFrameQueue.shift();
    closeFrameBitmap(entry.bitmap);
  }
  if (!hiddenVideo.paused) {
    hiddenVideo.pause();
  }
}

videoInput.addEventListener("change", () => {
  if (!videoInput.files || videoInput.files.length === 0) return;
  stopLiveVideoPlayback();
  if (videoObjectUrl) {
    URL.revokeObjectURL(videoObjectUrl);
    videoObjectUrl = null;
  }
  liveVideoTracks = [];
  liveTrackNextId = 1;
  liveLastCapturedTime = -1;
  liveLastDetectTime = -1;
  liveLastDetectMs = 0;
  liveLastPanelRenderTime = -1;
  liveLastKeyState = null;
  liveWatchlistCheckedPlates = new Set();
  wlAlertBanner.classList.add("hidden");
  const file = videoInput.files[0];
  videoObjectUrl = URL.createObjectURL(file);
  hiddenVideo.src = videoObjectUrl;
  hiddenVideo.onloadeddata = () => {
    drawCurrentVideoFrameWithOverlay();
    statusMsg.textContent = `Loaded video: ${file.name}. Click Play & Track Live.`;
    scanSummaryPill.textContent = "Video Ready";
  };
});

videoSeekBar.addEventListener("input", () => {
  if (!Number.isFinite(hiddenVideo.duration) || hiddenVideo.duration <= 0) return;
  const targetTime = (parseFloat(videoSeekBar.value) / 1000) * hiddenVideo.duration;
  liveLastCapturedTime = -1;
  liveLastDetectTime = -1;
  liveLastKeyState = null;
  seekHiddenVideo(targetTime).then(() => {
    if (!liveVideoPlaying) {
      drawCurrentVideoFrameWithOverlay();
    }
  });
});

playTrackVideoBtn.addEventListener("click", () => {
  if (!videoInput.files || videoInput.files.length === 0) {
    statusMsg.textContent = "Please select a video file first.";
    return;
  }
  if (hiddenVideo.ended) {
    hiddenVideo.currentTime = 0;
    liveLastCapturedTime = -1;
    liveLastDetectTime = -1;
    liveLastKeyState = null;
  }
  stopLiveVideoPlayback();
  liveVideoPlaying = true;
  const token = liveSessionToken;
  statusMsg.textContent = "Starting 30 FPS live interpolated tracking...";
  runSyncedVideoPlayback(token);
});

pauseVideoBtn.addEventListener("click", () => {
  stopLiveVideoPlayback();
  drawCurrentVideoFrameWithOverlay();
  statusMsg.textContent = "Video paused.";
});

restartVideoBtn.addEventListener("click", () => {
  if (!videoInput.files || videoInput.files.length === 0) {
    statusMsg.textContent = "Please select a video file first.";
    return;
  }
  stopLiveVideoPlayback();
  liveVideoTracks = [];
  liveTrackNextId = 1;
  liveLastCapturedTime = -1;
  liveLastDetectTime = -1;
  liveLastDetectMs = 0;
  liveLastPanelRenderTime = -1;
  liveLastKeyState = null;
  liveWatchlistCheckedPlates = new Set();
  wlAlertBanner.classList.add("hidden");
  platesContainer.innerHTML =
    '<div class="meta">Scanning video frames for confirmed plates...</div>';
  hiddenVideo.currentTime = 0;
  playTrackVideoBtn.click();
});

scanVideoBtn.addEventListener("click", async () => {
  if (!videoInput.files || videoInput.files.length === 0) {
    statusMsg.textContent = "Please select a video file first.";
    return;
  }
  const file = videoInput.files[0];
  const maxFrames = Math.min(16, Math.max(1, parseInt(maxVideoFramesInput.value || "8", 10)));
  const objectUrl = URL.createObjectURL(file);
  hiddenVideo.src = objectUrl;
  await new Promise((resolve) => {
    hiddenVideo.onloadedmetadata = () => resolve();
  });
  const duration = Math.max(hiddenVideo.duration || 1.0, 0.2);
  const offscreen = document.createElement("canvas");
  offscreen.width = hiddenVideo.videoWidth || 640;
  offscreen.height = hiddenVideo.videoHeight || 360;
  const octx = offscreen.getContext("2d");
  const country = countrySelect.value ? countrySelect.value : null;
  const frames = [];
  for (let i = 0; i < maxFrames; i++) {
    const targetTime = maxFrames === 1 ? 0 : (duration * 0.9 * i) / (maxFrames - 1);
    hiddenVideo.currentTime = targetTime;
    await new Promise((resolve) => {
      hiddenVideo.onseeked = () => resolve();
    });
    octx.drawImage(hiddenVideo, 0, 0, offscreen.width, offscreen.height);
    if (i === 0) {
      canvasPlaceholder.classList.add("hidden");
      previewCanvas.width = offscreen.width;
      previewCanvas.height = offscreen.height;
      ctx.drawImage(offscreen, 0, 0);
    }
    const b64 = offscreen.toDataURL("image/png").split(",")[1];
    frames.push({ image_base64: b64, mime_type: "image/png", country_code: country });
    statusMsg.textContent = `Sampling frame ${i + 1}/${maxFrames}...`;
  }
  URL.revokeObjectURL(objectUrl);
  statusMsg.textContent = "Running video inference...";
  const resp = await fetch("/v1/predict/video", {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ frames: frames, fps: 10.0 }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    statusMsg.textContent = `Error ${resp.status}: ${data.message || "Video scan failed"}`;
    rawJson.textContent = JSON.stringify(data, null, 2);
    return;
  }
  renderVideoResult(data);
  loadRuntimeTelemetry();
});

startCamBtn.addEventListener("click", async () => {
  try {
    mediaStream = await navigator.mediaDevices.getUserMedia({ video: true });
    webcamVideo.srcObject = mediaStream;
    statusMsg.textContent = "Camera started. Click Capture and Scan.";
  } catch (_err) {
    statusMsg.textContent = "Unable to access camera in browser.";
  }
});

function stopAutoScan() {
  if (autoScanTimer !== null) {
    clearInterval(autoScanTimer);
    autoScanTimer = null;
  }
  autoCamBtn.textContent = "Start Auto-Scan";
}

stopCamBtn.addEventListener("click", () => {
  stopAutoScan();
  if (mediaStream) {
    mediaStream.getTracks().forEach((t) => t.stop());
    mediaStream = null;
    webcamVideo.srcObject = null;
    statusMsg.textContent = "Camera stopped.";
  }
});

async function captureAndScanFrame() {
  if (!webcamVideo.videoWidth || scanBusy) return;
  scanBusy = true;
  try {
    canvasPlaceholder.classList.add("hidden");
    previewCanvas.width = webcamVideo.videoWidth;
    previewCanvas.height = webcamVideo.videoHeight;
    ctx.drawImage(webcamVideo, 0, 0);
    const b64 = previewCanvas.toDataURL("image/png").split(",")[1];
    await sendBase64Predict(b64, "image/png", previewCanvas);
  } finally {
    scanBusy = false;
  }
}

captureCamBtn.addEventListener("click", async () => {
  if (!webcamVideo.videoWidth) {
    statusMsg.textContent = "Start camera before capturing.";
    return;
  }
  await captureAndScanFrame();
});

autoCamBtn.addEventListener("click", () => {
  if (autoScanTimer !== null) {
    stopAutoScan();
    statusMsg.textContent = "Auto-scan paused.";
    return;
  }
  if (!webcamVideo.videoWidth) {
    statusMsg.textContent = "Start camera before auto-scanning.";
    return;
  }
  const ms = Math.min(10000, Math.max(300, parseInt(camIntervalMs.value || "1500", 10)));
  autoCamBtn.textContent = "Stop Auto-Scan";
  autoScanTimer = setInterval(captureAndScanFrame, ms);
  statusMsg.textContent = `Auto-scan active every ${ms} ms.`;
});

addWlBtn.addEventListener("click", async () => {
  const plate = (wlPlate.value || "").trim();
  if (plate.length < 2) {
    statusMsg.textContent = "Enter at least 2 characters for watchlist plate.";
    return;
  }
  const country = countrySelect.value || "TR";
  const resp = await fetch("/v1/watchlist/entry", {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      plate_text: plate,
      country_code: country,
      category: wlCategory.value,
      note: (wlNote.value || "").trim(),
    }),
  });
  if (resp.ok) {
    wlPlate.value = "";
    wlNote.value = "";
    await loadWatchlist();
  }
});

exportAuditCsvBtn.addEventListener("click", () => {
  const rows = ["timestamp_epoch_ms,country_code,plate_texts,confidences,latency_ms,cached"];
  for (const rec of lastAuditRecords) {
    const plates = `"${(rec.plate_texts || []).join(";")}"`;
    const confs = `"${(rec.confidences || []).join(";")}"`;
    rows.push(
      `${rec.timestamp_epoch_ms},${rec.country_code},${plates},`
      + `${confs},${rec.latency_ms},${rec.cached}`
    );
  }
  const blob = new Blob([rows.join("\n")], { type: "text/csv;charset=utf-8;" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "plate_audit_scans.csv";
  a.click();
  URL.revokeObjectURL(url);
});

refreshWlBtn.addEventListener("click", loadWatchlist);
refreshAuditBtn.addEventListener("click", () => {
  loadAuditSummary();
  searchAuditScans();
});
checkQualityBtn.addEventListener("click", async () => {
  if (!selectedImageFile) {
    qualityBanner.textContent = "Select an image first to check quality.";
    return;
  }
  const { base64Payload, mime } = await readSelectedImagePayload();
  const resp = await fetch("/v1/quality/assess", {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ image_base64: base64Payload, mime_type: mime }),
  });
  const q = await resp.json();
  if (!resp.ok) {
    qualityBanner.textContent = `Quality error: ${q.message || resp.status}`;
    return;
  }
  const issuesText = (q.issues || []).join(", ") || "none";
  qualityBanner.textContent =
    `Quality: ${Math.round(q.quality_score * 100)}%`
    + ` | Brightness: ${q.mean_brightness.toFixed(1)}`
    + ` | Sharpness: ${q.sharpness_gradient.toFixed(1)}`
    + ` | Issues: ${issuesText}`;
});
annotateImageBtn.addEventListener("click", async () => {
  if (!selectedImageFile) {
    statusMsg.textContent = "Please choose an image file first.";
    return;
  }
  statusMsg.textContent = "Generating annotated PNG...";
  const { base64Payload, mime } = await readSelectedImagePayload();
  const country = countrySelect.value ? countrySelect.value : null;
  const resp = await fetch("/v1/predict/annotated", {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      image_base64: base64Payload,
      mime_type: mime,
      country_code: country,
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    statusMsg.textContent = `Error ${resp.status}: ${data.message || "Annotate failed"}`;
    return;
  }
  const dataUrl = `data:image/png;base64,${data.annotated_image_base64}`;
  const annImg = await new Promise((resolve) => {
    const i = new Image();
    i.onload = () => resolve(i);
    i.src = dataUrl;
  });
  canvasPlaceholder.classList.add("hidden");
  previewCanvas.width = annImg.naturalWidth;
  previewCanvas.height = annImg.naturalHeight;
  ctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
  ctx.drawImage(annImg, 0, 0);
  const a = document.createElement("a");
  a.href = dataUrl;
  a.download = "annotated_plate.png";
  a.click();
  statusMsg.textContent = `Exported annotated PNG (${(data.plates || []).length} plates).`;
  loadAuditSummary();
  loadRecentAudit();
  loadActiveLearningQueue();
  loadRuntimeTelemetry();
});
validatePlateBtn.addEventListener("click", async () => {
  const raw = (validatorPlateInput.value || "").trim();
  if (!raw) {
    validatorResult.textContent = "Enter a plate text to validate.";
    return;
  }
  const resp = await fetch("/v1/profiles/validate", {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      plate_text: raw,
      country_code: countrySelect.value || "TR",
    }),
  });
  const data = await resp.json();
  validatorResult.textContent = resp.ok
    ? `[${data.country_code}] ${data.corrected_text} (valid: ${data.is_valid_format})`
    : `Validation error: ${data.message || resp.status}`;
});
detectCountryBtn.addEventListener("click", async () => {
  const raw = (validatorPlateInput.value || "").trim();
  if (!raw) {
    validatorResult.textContent = "Enter a plate text to auto-detect.";
    return;
  }
  const resp = await fetch("/v1/profiles/detect", {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({ plate_text: raw }),
  });
  const data = await resp.json();
  validatorResult.textContent = resp.ok
    ? `Detected: ${data.country_code} -> ${data.corrected_text}`
    + ` (valid: ${data.is_valid_format})`
    : `Detect error: ${data.message || resp.status}`;
});
async function loadActiveLearningQueue() {
  try {
    const resp = await fetch("/v1/active-learning/queue?limit=10", { headers: getApiHeaders() });
    if (!resp.ok) {
      alQueueList.textContent = "Active learning queue unavailable.";
      return;
    }
    const data = await resp.json();
    kpiAlQueued.textContent = String(data.total_enqueued || 0);
    alQueueSummary.textContent = `Queued: ${data.total_enqueued} (showing ${data.count})`;
    const candidates = data.candidates || [];
    if (candidates.length === 0) {
      alQueueList.textContent = "No hard examples queued.";
      return;
    }
    alQueueList.innerHTML = candidates
      .map((c) => {
        const reasons = escapeHtml((c.reasons || []).join(", "));
        const score = escapeHtml((c.priority_score || 0).toFixed(2));
        const plateText = escapeHtml(c.plate_text || "(empty)");
        const countryCode = escapeHtml(c.country_code || "");
        return (
          `<div class="audit-item"><span><strong>${plateText}</strong>`
          + ` | ${countryCode} | ${reasons}</span>`
          + `<span class="badge">${score}</span></div>`
        );
      })
      .join("");
  } catch (_err) {
    alQueueList.textContent = "Failed to load active learning queue.";
  }
}

downloadServerCsvBtn.addEventListener("click", () => {
  const a = document.createElement("a");
  a.href = "/v1/audit/export.csv?limit=500";
  a.download = "plate_audit_export.csv";
  a.click();
});
pruneAuditBtn.addEventListener("click", async () => {
  const cutoff = Date.now() + 1000;
  const resp = await fetch(`/v1/audit/prune?older_than_epoch_ms=${cutoff}`, {
    method: "DELETE",
    headers: getApiHeaders(),
  });
  if (resp.ok) {
    const data = await resp.json();
    statusMsg.textContent = `Pruned ${data.deleted_count} audit record(s).`;
    loadAuditSummary();
    loadRecentAudit();
  }
});
refreshAlBtn.addEventListener("click", loadActiveLearningQueue);
clearAlBtn.addEventListener("click", async () => {
  const resp = await fetch("/v1/active-learning/queue", {
    method: "DELETE",
    headers: getApiHeaders(),
  });
  if (resp.ok) {
    const data = await resp.json();
    statusMsg.textContent = `Cleared ${data.cleared_count} active learning candidate(s).`;
    await loadActiveLearningQueue();
  }
});
clearCacheBtn.addEventListener("click", async () => {
  const resp = await fetch("/v1/cache", {
    method: "DELETE",
    headers: getApiHeaders(),
  });
  if (resp.ok) {
    const data = await resp.json();
    statusMsg.textContent = `Cleared ${data.cleared_entries} cached inference item(s).`;
    await loadRuntimeTelemetry();
  }
});
searchAuditBtn.addEventListener("click", searchAuditScans);
clearAuditSearchBtn.addEventListener("click", () => {
  auditSearchPlate.value = "";
  loadRecentAudit();
});

async function loadParkingStatus() {
  try {
    const resp = await fetch("/v1/parking/status", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const occ = Number(data.occupancy_count || 0);
    const cap = Math.max(1, Number(data.capacity || 500));
    const rev = Number(data.total_revenue || 0).toFixed(2);
    const pct = Math.min(100, Math.round((occ / cap) * 100));
    if (kpiParkingOccupancy) kpiParkingOccupancy.textContent = `${occ} / ${cap}`;
    if (kpiParkingRevenue) kpiParkingRevenue.textContent = `Gelir: ${rev} TRY`;
    if (parkingOccupancyLabel) parkingOccupancyLabel.textContent = `${occ} / ${cap} İçeride (${pct}%)`;
    if (parkingOccupancyFill) parkingOccupancyFill.style.width = `${pct}%`;
    if (parkingRevenueTotal) parkingRevenueTotal.textContent = `${rev} TRY`;

    const active = data.active_sessions || [];
    if (parkingActiveList) {
      if (active.length === 0) {
        parkingActiveList.innerHTML = '<div class="meta">İçeride aktif araç yok.</div>';
      } else {
        parkingActiveList.innerHTML = active
          .slice()
          .reverse()
          .map((s) => {
            const safePlate = escapeHtml(s.plate_text);
            const safeCountry = escapeHtml(s.country_code || "TR");
            const entryTime = escapeHtml(new Date(s.entry_timestamp_ms).toLocaleTimeString("tr-TR"));
            const vipTag = s.is_vip ? '<span class="cat-pill cat-vip">VIP</span>' : "";
            return (
              `<div class="audit-item">`
              + `<span><strong>${safePlate}</strong> (${safeCountry})${vipTag} &middot; ${entryTime}</span>`
              + `<button type="button" class="mini-action-btn" data-exit-plate="${safePlate}" data-exit-country="${safeCountry}">Çıkış Yap</button>`
              + `</div>`
            );
          })
          .join("");
      }
    }

    const closed = data.closed_sessions || [];
    if (parkingClosedList) {
      if (closed.length === 0) {
        parkingClosedList.innerHTML = '<div class="meta">Henüz kapanmış oturum yok.</div>';
      } else {
        parkingClosedList.innerHTML = closed
          .slice()
          .reverse()
          .slice(0, 15)
          .map((s) => {
            const safePlate = escapeHtml(s.plate_text);
            const fee = escapeHtml(Number(s.fee_amount || 0).toFixed(2));
            const curr = escapeHtml(s.currency || "TRY");
            const mins = escapeHtml(Number(s.duration_minutes || 0).toFixed(1));
            return (
              `<div class="audit-item">`
              + `<span><strong>${safePlate}</strong> &middot; ${mins} dk</span>`
              + `<span class="badge">${fee} ${curr}</span>`
              + `</div>`
            );
          })
          .join("");
      }
    }
  } catch (_err) {}
}

async function submitParkingGate(direction, plateText, countryCode) {
  const cleanPlate = (plateText || "").trim();
  if (cleanPlate.length < 2) {
    if (parkingResultMsg) {
      parkingResultMsg.textContent = "Lütfen en az 2 karakterli bir plaka girin.";
    }
    return;
  }
  const endpoint = direction === "exit" ? "/v1/parking/exit" : "/v1/parking/entry";
  const resp = await fetch(endpoint, {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      plate_text: cleanPlate,
      country_code: countryCode || countrySelect.value || "TR",
      timestamp_ms: Date.now(),
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    const errText = `Hata ${resp.status}: ${data.message || "İşlem başarısız"}`;
    if (parkingResultMsg) parkingResultMsg.textContent = errText;
    statusMsg.textContent = errText;
    return;
  }
  const feeText = data.session && typeof data.session.fee_amount === "number"
    ? ` | Ücret: ${data.session.fee_amount.toFixed(2)} ${data.session.currency}`
    : "";
  const msg = `Bariyer: ${data.open_barrier ? "AÇILDI" : "REDDEDİLDİ"} (${data.reason})${feeText}`;
  if (parkingResultMsg) parkingResultMsg.textContent = msg;
  statusMsg.textContent = msg;
  await loadParkingStatus();
}

if (openManualEntryBtn) {
  openManualEntryBtn.addEventListener("click", () => {
    switchWorkspaceView("parking", "parkingView", null, "İçerideki Araçlar & Bariyer");
    if (parkingPlateInput) {
      if (lastDetectedPlate && lastDetectedPlate.plate_text) {
        parkingPlateInput.value = lastDetectedPlate.plate_text;
      }
      parkingPlateInput.focus();
    }
  });
}

if (manualBarrierBtn) {
  manualBarrierBtn.addEventListener("click", async () => {
    if (lastDetectedPlate && lastDetectedPlate.plate_text) {
      await submitParkingGate(
        "entry",
        lastDetectedPlate.plate_text,
        lastDetectedPlate.country_code || countrySelect.value || "TR"
      );
      return;
    }
    switchWorkspaceView("parking", "parkingView", null, "İçerideki Araçlar & Bariyer");
    if (parkingPlateInput) parkingPlateInput.focus();
  });
}

if (parkingEntryBtn) {
  parkingEntryBtn.addEventListener("click", async () => {
    await submitParkingGate("entry", parkingPlateInput ? parkingPlateInput.value : "", countrySelect.value || "TR");
  });
}

if (parkingExitBtn) {
  parkingExitBtn.addEventListener("click", async () => {
    await submitParkingGate("exit", parkingPlateInput ? parkingPlateInput.value : "", countrySelect.value || "TR");
  });
}

if (parkingActiveList) {
  parkingActiveList.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-exit-plate]");
    if (!btn) return;
    await submitParkingGate("exit", btn.dataset.exitPlate || "", btn.dataset.exitCountry || "TR");
  });
}

if (liveMovementsList) {
  liveMovementsList.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-park-plate]");
    if (!btn) return;
    await submitParkingGate("entry", btn.dataset.parkPlate || "", btn.dataset.parkCountry || "TR");
  });
}

if (refreshMovementsBtn) {
  refreshMovementsBtn.addEventListener("click", () => {
    loadRecentAudit();
    loadAuditSummary();
  });
}

if (refreshParkingBtn) {
  refreshParkingBtn.addEventListener("click", loadParkingStatus);
}

if (wlCheckBtn) {
  wlCheckBtn.addEventListener("click", async () => {
    const rawPlate = (wlCheckInput ? wlCheckInput.value : "").trim();
    if (rawPlate.length < 2) {
      if (wlCheckResult) wlCheckResult.textContent = "Lütfen en az 2 karakterli bir plaka girin.";
      return;
    }
    try {
      const resp = await fetch("/v1/watchlist/check", {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          plate_text: rawPlate,
          country_code: countrySelect.value || "TR",
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        if (wlCheckResult) {
          wlCheckResult.textContent = `Hata ${resp.status}: ${data.message || "Sorgu başarısız"}`;
        }
        return;
      }
      if (data.matched) {
        const cats = (data.matches || [])
          .map((m) => `${m.entry.plate_text} [${m.entry.category}]`)
          .join(", ");
        if (wlCheckResult) wlCheckResult.textContent = `EŞLEŞME BULUNDU: ${cats}`;
      } else if (wlCheckResult) {
        wlCheckResult.textContent = `${rawPlate.toUpperCase()} için tanımlı kural bulunamadı.`;
      }
    } catch (_err) {
      if (wlCheckResult) wlCheckResult.textContent = "Watchlist sorgusu başarısız.";
    }
  });
}

if (saveApiKeyBtn) {
  saveApiKeyBtn.addEventListener("click", () => {
    const keyVal = (apiKeyInput ? apiKeyInput.value : "").trim();
    try {
      if (keyVal) {
        window.sessionStorage.setItem("pv_api_key", keyVal);
        statusMsg.textContent = "API anahtarı oturuma kaydedildi.";
      } else {
        window.sessionStorage.removeItem("pv_api_key");
        statusMsg.textContent = "API anahtarı oturumdan temizlendi.";
      }
    } catch (_err) {}
    loadServiceInfo();
    loadWatchlist();
    loadAuditSummary();
    loadRecentAudit();
    loadActiveLearningQueue();
    loadRuntimeTelemetry();
    loadParkingStatus();
  });
}

updateLiveDateBadge();
setInterval(updateLiveDateBadge, 30000);
checkReadiness();
loadServiceInfo();
loadWatchlist();
loadAuditSummary();
loadRecentAudit();
loadActiveLearningQueue();
loadRuntimeTelemetry();
loadParkingStatus();
