import html
from collections.abc import Sequence
from typing import Final

DEFAULT_UI_COUNTRY_CODES: Final[tuple[str, ...]] = (
    "TR",
    "DE",
    "GB",
    "FR",
    "IT",
    "ES",
    "NL",
    "US",
)


def _render_country_options(country_codes: Sequence[str]) -> str:
    lines = ['<option value="">AUTO (Multi-Country)</option>']
    has_tr = any(code.upper() == "TR" for code in country_codes)
    for idx, raw_code in enumerate(country_codes):
        code = html.escape(raw_code.strip().upper(), quote=True)
        if not code:
            continue
        is_selected = code == "TR" or (not has_tr and idx == 0)
        selected_attr = " selected" if is_selected else ""
        lines.append(f'<option value="{code}"{selected_attr}>{code}</option>')
    return "\n            ".join(lines)


def render_scanner_html(
    title: str = "Plate-Vision Scanner",
    version: str = "0.1.0",
    country_codes: Sequence[str] | None = None,
) -> str:
    safe_title = html.escape(title, quote=True)
    safe_version = html.escape(version, quote=True)
    codes = (
        tuple(country_codes)
        if country_codes is not None and len(country_codes) > 0
        else DEFAULT_UI_COUNTRY_CODES
    )
    options_html = _render_country_options(codes)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{safe_title}</title>
  <style>
    :root {{
      --bg: #0b1120;
      --panel: #111a2e;
      --border: #233252;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --ok: #22c55e;
      --warn: #f59e0b;
      --err: #ef4444;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }}
    header {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 16px 24px;
      background: var(--panel);
      border-bottom: 1px solid var(--border);
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    .brand h1 {{
      margin: 0;
      font-size: 1.25rem;
      font-weight: 700;
    }}
    .badge {{
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.78rem;
      background: #1e293b;
      color: var(--accent);
      border: 1px solid var(--border);
    }}
    .status-pill {{
      padding: 4px 12px;
      border-radius: 999px;
      font-size: 0.8rem;
      font-weight: 600;
      border: 1px solid var(--border);
    }}
    .status-ok {{ background: rgba(34, 197, 94, 0.14); color: var(--ok); }}
    .status-warn {{ background: rgba(245, 158, 11, 0.14); color: var(--warn); }}
    .nav-actions {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    a.btn-link {{
      color: var(--accent);
      text-decoration: none;
      font-size: 0.9rem;
      font-weight: 600;
    }}
    main {{
      max-width: 1220px;
      margin: 24px auto;
      padding: 0 20px;
      display: grid;
      grid-template-columns: 1.2fr 1fr;
      gap: 20px;
    }}
    @media (max-width: 920px) {{
      main {{ grid-template-columns: 1fr; }}
    }}
    .card {{
      background: var(--panel);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 20px;
    }}
    .tabs {{
      display: flex;
      gap: 8px;
      margin-bottom: 16px;
      flex-wrap: wrap;
    }}
    .tab-btn {{
      padding: 8px 14px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: #0f172a;
      color: var(--muted);
      cursor: pointer;
      font-weight: 600;
    }}
    .tab-btn.active {{
      background: var(--accent);
      color: #0b1120;
      border-color: var(--accent);
    }}
    .controls-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
      margin-bottom: 16px;
    }}
    label {{
      font-size: 0.85rem;
      color: var(--muted);
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}
    select, input[type="number"], input[type="text"] {{
      padding: 8px 10px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: #0f172a;
      color: var(--text);
    }}
    .alert-banner {{
      padding: 10px 14px;
      border-radius: 8px;
      border: 1px solid var(--err);
      background: rgba(239, 68, 68, 0.16);
      color: #fecaca;
      font-weight: 700;
      margin-bottom: 10px;
    }}
    button.primary {{
      padding: 10px 16px;
      border-radius: 8px;
      border: none;
      background: var(--accent);
      color: #0b1120;
      font-weight: 700;
      cursor: pointer;
    }}
    button.secondary {{
      padding: 8px 14px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: #0f172a;
      color: var(--text);
      font-weight: 600;
      cursor: pointer;
    }}
    .drop-zone {{
      border: 2px dashed var(--border);
      border-radius: 10px;
      padding: 24px;
      text-align: center;
      cursor: pointer;
      transition: border-color 0.2s ease;
      margin-bottom: 14px;
    }}
    .drop-zone.dragover {{
      border-color: var(--accent);
      background: rgba(56, 189, 248, 0.08);
    }}
    canvas {{
      width: 100%;
      max-height: 420px;
      object-fit: contain;
      background: #060a14;
      border-radius: 8px;
      border: 1px solid var(--border);
    }}
    video {{
      width: 100%;
      max-height: 300px;
      border-radius: 8px;
      border: 1px solid var(--border);
      background: #000;
    }}
    .hidden {{ display: none; }}
    .plate-card {{
      border: 1px solid var(--border);
      background: #0f172a;
      border-radius: 8px;
      padding: 12px;
      margin-bottom: 10px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
    }}
    .plate-text {{
      font-size: 1.35rem;
      font-weight: 800;
      letter-spacing: 1px;
      color: #f8fafc;
    }}
    .meta {{
      font-size: 0.82rem;
      color: var(--muted);
    }}
    pre {{
      background: #060a14;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      max-height: 240px;
      font-size: 0.8rem;
      color: #cbd5e1;
    }}
    .audit-item {{
      border-bottom: 1px solid var(--border);
      padding: 8px 0;
      font-size: 0.85rem;
    }}
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <h1>{safe_title}</h1>
      <span class="badge">v{safe_version}</span>
      <span id="runtimeInfoBadge" class="badge">Backend: ...</span>
      <span id="readyPill" class="status-pill status-warn">Checking...</span>
    </div>
    <div class="nav-actions">
      <a class="btn-link" href="/docs" target="_blank" rel="noopener">API Docs (/docs)</a>
      <a class="btn-link" href="/metrics" target="_blank" rel="noopener">Metrics</a>
    </div>
  </header>

  <main>
    <section class="card">
      <div class="tabs">
        <button type="button" class="tab-btn active" data-tab="imageTab">Image Scan</button>
        <button type="button" class="tab-btn" data-tab="videoTab">Video Scan</button>
        <button type="button" class="tab-btn" data-tab="cameraTab">Webcam</button>
      </div>

      <div class="controls-row">
        <label>
          Country Profile
          <select id="countryCode">
            {options_html}
          </select>
        </label>
      </div>

      <div id="imageTab" class="tab-panel">
        <div id="dropZone" class="drop-zone">
          <p>Drop a vehicle image here or click to select (.png, .jpg, .webp)</p>
          <input
            id="imageInput"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            class="hidden"
          >
        </div>
        <div class="controls-row">
          <button id="scanImageBtn" type="button" class="primary">Scan Selected Image</button>
          <button id="checkQualityBtn" type="button" class="secondary">Check Quality</button>
          <button id="annotateImageBtn" type="button" class="secondary">
            Download Annotated PNG
          </button>
          <select id="redactMode">
            <option value="blur">Blur Plates</option>
            <option value="pixelate">Pixelate Plates</option>
            <option value="solid_fill">Solid Fill</option>
          </select>
          <button id="redactImageBtn" type="button" class="secondary">Redact Plates</button>
          <button id="downloadRedactedBtn" type="button" class="secondary hidden">
            Download Redacted PNG
          </button>
        </div>
      </div>

      <div id="videoTab" class="tab-panel hidden">
        <div class="controls-row">
          <label>
            Video File (.mp4, .avi, .mov, .webm)
            <input id="videoInput" type="file" accept="video/*">
          </label>
          <label>
            Max Sample Frames (1-16)
            <input id="maxVideoFrames" type="number" min="1" max="16" value="8">
          </label>
        </div>
        <div class="controls-row">
          <button id="scanVideoBtn" type="button" class="primary">Scan Video Frames</button>
        </div>
        <video id="hiddenVideo" class="hidden" muted playsinline></video>
      </div>

      <div id="cameraTab" class="tab-panel hidden">
        <video id="webcamVideo" autoplay muted playsinline></video>
        <div class="controls-row" style="margin-top: 12px;">
          <label>
            Auto-Scan Interval (ms)
            <input id="camIntervalMs" type="number" min="300" max="10000" value="1500">
          </label>
          <button id="startCamBtn" type="button" class="secondary">Start Camera</button>
          <button id="captureCamBtn" type="button" class="primary">Capture and Scan</button>
          <button id="autoCamBtn" type="button" class="secondary">Start Auto-Scan</button>
          <button id="stopCamBtn" type="button" class="secondary">Stop Camera</button>
        </div>
      </div>

      <div id="qualityBanner" class="meta" style="margin-bottom: 8px;"></div>
      <canvas id="previewCanvas" width="640" height="360"></canvas>
    </section>

    <section class="card">
      <h2 style="margin-top: 0;">Scan Results</h2>
      <div id="wlAlertBanner" class="alert-banner hidden"></div>
      <div id="statusMsg" class="meta">Select an image, video, or camera frame to scan.</div>
      <div id="platesContainer" style="margin-top: 12px;"></div>

      <h3>Raw JSON Response</h3>
      <pre id="rawJson">{{}}</pre>

      <div class="controls-row" style="justify-content: space-between; margin-top: 16px;">
        <h3 style="margin: 0;">Watchlist</h3>
        <button id="refreshWlBtn" type="button" class="secondary">Refresh</button>
      </div>
      <div class="controls-row" style="margin-top: 8px;">
        <input id="wlPlate" type="text" placeholder="34ABC123">
        <select id="wlCategory">
          <option value="stolen">stolen</option>
          <option value="blocklist">blocklist</option>
          <option value="vip">vip</option>
          <option value="allowlist">allowlist</option>
        </select>
        <input id="wlNote" type="text" placeholder="Note (optional)">
        <button id="addWlBtn" type="button" class="primary">Add Entry</button>
      </div>
      <div id="wlList" class="meta">Loading watchlist...</div>

      <div class="controls-row" style="justify-content: space-between; margin-top: 16px;">
        <h3 style="margin: 0;">Plate Format Validator</h3>
      </div>
      <div class="controls-row" style="margin-top: 8px;">
        <input id="validatorPlateInput" type="text" placeholder="34 A8C 123">
        <button id="validatePlateBtn" type="button" class="secondary">Validate</button>
        <button id="detectCountryBtn" type="button" class="secondary">Auto-Detect Country</button>
      </div>
      <div id="validatorResult" class="meta" style="margin-bottom: 8px;"></div>

      <div class="controls-row" style="justify-content: space-between; margin-top: 16px;">
        <h3 style="margin: 0;">Recent Audit Scans</h3>
        <div class="controls-row" style="margin: 0;">
          <button id="exportAuditCsvBtn" type="button" class="secondary">Export CSV</button>
          <button id="downloadServerCsvBtn" type="button" class="secondary">Server CSV</button>
          <button id="pruneAuditBtn" type="button" class="secondary">Prune All</button>
          <button id="refreshAuditBtn" type="button" class="secondary">Refresh</button>
        </div>
      </div>
      <div id="auditSummaryStrip" class="meta" style="margin-bottom: 8px;">
        Total: 0 | Unique: 0 | Avg latency: 0.0 ms
      </div>
      <div class="controls-row" style="margin-bottom: 8px;">
        <input id="auditSearchPlate" type="text" placeholder="Search plate (e.g. 34ABC)">
        <button id="searchAuditBtn" type="button" class="secondary">Search</button>
        <button id="clearAuditSearchBtn" type="button" class="secondary">Clear</button>
      </div>
      <div id="auditList" class="meta">Loading...</div>

      <div class="controls-row" style="justify-content: space-between; margin-top: 16px;">
        <h3 style="margin: 0;">Active Learning Queue</h3>
        <div class="controls-row" style="margin: 0;">
          <button id="refreshAlBtn" type="button" class="secondary">Refresh</button>
          <button id="clearAlBtn" type="button" class="secondary">Clear Queue</button>
        </div>
      </div>
      <div id="alQueueSummary" class="meta" style="margin-bottom: 8px;">Queued: 0</div>
      <div id="alQueueList" class="meta">No hard examples queued.</div>
    </section>
  </main>

  <script>
    const readyPill = document.getElementById("readyPill");
    const runtimeInfoBadge = document.getElementById("runtimeInfoBadge");
    const countrySelect = document.getElementById("countryCode");
    const dropZone = document.getElementById("dropZone");
    const imageInput = document.getElementById("imageInput");
    const scanImageBtn = document.getElementById("scanImageBtn");
    const checkQualityBtn = document.getElementById("checkQualityBtn");
    const annotateImageBtn = document.getElementById("annotateImageBtn");
    const qualityBanner = document.getElementById("qualityBanner");
    const redactMode = document.getElementById("redactMode");
    const redactImageBtn = document.getElementById("redactImageBtn");
    const downloadRedactedBtn = document.getElementById("downloadRedactedBtn");
    const videoInput = document.getElementById("videoInput");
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

    let selectedImageFile = null;
    let lastRedactedDataUrl = null;
    let mediaStream = null;
    let autoScanTimer = null;
    let scanBusy = false;
    let lastAuditRecords = [];

    document.querySelectorAll(".tab-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".tab-panel").forEach((p) => p.classList.add("hidden"));
        btn.classList.add("active");
        document.getElementById(btn.dataset.tab).classList.remove("hidden");
      }});
    }});

    async function checkReadiness() {{
      try {{
        const resp = await fetch("/readyz");
        const data = await resp.json();
        if (resp.ok && data.ready) {{
          readyPill.textContent = "Models Ready";
          readyPill.className = "status-pill status-ok";
        }} else {{
          readyPill.textContent = "Models Not Loaded";
          readyPill.className = "status-pill status-warn";
        }}
      }} catch (_err) {{
        readyPill.textContent = "Server Offline";
        readyPill.className = "status-pill status-warn";
      }}
    }}

    async function loadServiceInfo() {{
      try {{
        const resp = await fetch("/v1/info");
        if (!resp.ok) return;
        const info = await resp.json();
        runtimeInfoBadge.textContent =
          `Backend: ${{info.inference_backend}} | Audit: ${{info.audit_storage_backend}}`;
      }} catch (_err) {{}}
    }}

    function renderAuditRecords(records) {{
      lastAuditRecords = records || [];
      if (lastAuditRecords.length === 0) {{
        auditList.textContent = "No matching scans recorded.";
        return;
      }}
      auditList.innerHTML = lastAuditRecords
        .slice()
        .reverse()
        .map((rec) => {{
          const text = (rec.plate_texts || []).join(", ") || "(none)";
          const ms = rec.latency_ms.toFixed(1);
          return (
            `<div class="audit-item"><strong>${{text}}</strong>`
            + ` | ${{rec.country_code}} | ${{ms}} ms | cached: ${{rec.cached}}</div>`
          );
        }})
        .join("");
    }}

    async function loadAuditSummary() {{
      try {{
        const resp = await fetch("/v1/audit/summary");
        if (!resp.ok) return;
        const data = await resp.json();
        const avgMs = (data.mean_latency_ms || 0).toFixed(1);
        auditSummaryStrip.textContent =
          `Total: ${{data.total_records}} | Unique: ${{data.unique_plates}}`
          + ` | Avg latency: ${{avgMs}} ms`;
      }} catch (_err) {{}}
    }}

    async function loadRecentAudit() {{
      try {{
        const resp = await fetch("/v1/audit/recent?limit=10");
        if (!resp.ok) {{
          auditList.textContent = "Audit history unavailable.";
          return;
        }}
        const data = await resp.json();
        renderAuditRecords(data.records || []);
      }} catch (_err) {{
        auditList.textContent = "Failed to load audit records.";
      }}
    }}

    async function searchAuditScans() {{
      const query = (auditSearchPlate.value || "").trim();
      if (!query) {{
        await loadRecentAudit();
        return;
      }}
      try {{
        const encoded = encodeURIComponent(query);
        const resp = await fetch(`/v1/audit/search?plate=${{encoded}}&limit=20`);
        if (!resp.ok) {{
          auditList.textContent = "Audit search failed.";
          return;
        }}
        const data = await resp.json();
        renderAuditRecords(data.records || []);
      }} catch (_err) {{
        auditList.textContent = "Audit search failed.";
      }}
    }}

    async function loadWatchlist() {{
      try {{
        const resp = await fetch("/v1/watchlist/entries");
        if (!resp.ok) {{
          wlList.textContent = "Watchlist unavailable.";
          return;
        }}
        const data = await resp.json();
        const entries = data.entries || [];
        if (entries.length === 0) {{
          wlList.textContent = "No watchlist entries yet.";
          return;
        }}
        wlList.innerHTML = entries
          .map((e) => {{
            const noteText = e.note ? ` (${{e.note}})` : "";
            const p = encodeURIComponent(e.plate_text);
            const c = encodeURIComponent(e.country_code);
            return (
              `<div class="audit-item" style="display:flex;justify-content:space-between;">`
              + `<span><strong>${{e.plate_text}}</strong> [${{e.category}}]`
              + ` ${{e.country_code}}${{noteText}}</span>`
              + `<button type="button" class="secondary"`
              + ` onclick="removeWlEntry('${{p}}','${{c}}')">Remove</button></div>`
            );
          }})
          .join("");
      }} catch (_err) {{
        wlList.textContent = "Failed to load watchlist.";
      }}
    }}

    async function removeWlEntry(plateEnc, countryEnc) {{
      await fetch(`/v1/watchlist/entry?plate_text=${{plateEnc}}&country_code=${{countryEnc}}`, {{
        method: "DELETE",
      }});
      await loadWatchlist();
    }}
    window.removeWlEntry = removeWlEntry;

    async function checkWatchlistMatches(plates) {{
      wlAlertBanner.classList.add("hidden");
      wlAlertBanner.textContent = "";
      if (!plates || plates.length === 0) return;
      const alerts = [];
      for (const p of plates) {{
        try {{
          const resp = await fetch("/v1/watchlist/check", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify({{
              plate_text: p.plate_text,
              country_code: p.country_code || "TR",
            }}),
          }});
          if (resp.ok) {{
            const data = await resp.json();
            if (data.matched) {{
              const cats = (data.matches || []).map((m) => m.entry.category).join(", ");
              alerts.push(`${{p.plate_text}} [${{cats}}]`);
            }}
          }}
        }} catch (_err) {{}}
      }}
      if (alerts.length > 0) {{
        wlAlertBanner.textContent = `WATCHLIST ALERT: ${{alerts.join(" | ")}}`;
        wlAlertBanner.classList.remove("hidden");
      }}
    }}

    function drawImageWithDetections(imgSource, plates) {{
      const width = imgSource.videoWidth || imgSource.naturalWidth || imgSource.width || 640;
      const height = imgSource.videoHeight || imgSource.naturalHeight || imgSource.height || 360;
      previewCanvas.width = width;
      previewCanvas.height = height;
      ctx.clearRect(0, 0, width, height);
      ctx.drawImage(imgSource, 0, 0, width, height);
      if (!plates) return;
      ctx.lineWidth = Math.max(2, Math.round(width / 220));
      ctx.font = `bold ${{Math.max(14, Math.round(width / 34))}}px sans-serif`;
      plates.forEach((p) => {{
        const b = p.bbox;
        ctx.strokeStyle = "#22c55e";
        ctx.strokeRect(b.x_min, b.y_min, b.x_max - b.x_min, b.y_max - b.y_min);
        const label = `${{p.plate_text}} (${{Math.round(p.combined_confidence * 100)}}%)`;
        const textWidth = ctx.measureText(label).width + 10;
        const labelY = Math.max(20, b.y_min - 6);
        ctx.fillStyle = "rgba(11, 17, 32, 0.85)";
        ctx.fillRect(b.x_min, labelY - 20, textWidth, 24);
        ctx.fillStyle = "#38bdf8";
        ctx.fillText(label, b.x_min + 5, labelY - 3);
      }});
    }}

    function renderImageResult(data, imgSource) {{
      drawImageWithDetections(imgSource, data.plates || []);
      rawJson.textContent = JSON.stringify(data, null, 2);
      const plates = data.plates || [];
      const ms = data.latency_ms.toFixed(2);
      statusMsg.textContent = `Detected ${{plates.length}} plate(s) in ${{ms}} ms.`;
      if (plates.length === 0) {{
        platesContainer.innerHTML = '<div class="meta">No plates detected above threshold.</div>';
        return;
      }}
      platesContainer.innerHTML = plates.map((p) => `
        <div class="plate-card">
          <div>
            <div class="plate-text">${{p.plate_text}}</div>
            <div class="meta">
              Country: ${{p.country_code}} | Raw: ${{p.raw_text}} | Valid: ${{p.is_valid_format}}
            </div>
          </div>
          <div class="badge">${{Math.round(p.combined_confidence * 100)}}%</div>
        </div>
      `).join("");
    }}

    function renderVideoResult(data) {{
      rawJson.textContent = JSON.stringify(data, null, 2);
      const tracks = data.final_tracks || [];
      statusMsg.textContent =
        `Processed ${{data.frames_processed}} frames, tracked ${{data.unique_tracks}} plate(s).`;
      if (tracks.length === 0) {{
        platesContainer.innerHTML = '<div class="meta">No stabilized plate tracks found.</div>';
        return;
      }}
      platesContainer.innerHTML = tracks.map((t) => `
        <div class="plate-card">
          <div>
            <div class="plate-text">${{t.consensus_text}}</div>
            <div class="meta">
              Track #${{t.track_id}} | Votes: ${{t.vote_count}}
              | Agreement: ${{Math.round(t.agreement_ratio * 100)}}%
            </div>
          </div>
          <div class="badge">${{Math.round(t.consensus_confidence * 100)}}%</div>
        </div>
      `).join("");
    }}

    function handleImageFile(file) {{
      selectedImageFile = file;
      statusMsg.textContent = `Selected image: ${{file.name}}. Click Scan Selected Image.`;
      const reader = new FileReader();
      reader.onload = () => {{
        const img = new Image();
        img.onload = () => drawImageWithDetections(img, []);
        img.onerror = () => {{
          statusMsg.textContent = `Unable to preview selected image: ${{file.name}}`;
        }};
        img.src = reader.result;
      }};
      reader.readAsDataURL(file);
    }}

    imageInput.addEventListener("click", (e) => e.stopPropagation());
    dropZone.addEventListener("click", (e) => {{
      if (e.target !== imageInput) {{
        imageInput.value = "";
        imageInput.click();
      }}
    }});
    dropZone.addEventListener("dragover", (e) => {{
      e.preventDefault();
      dropZone.classList.add("dragover");
    }});
    dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
    dropZone.addEventListener("drop", (e) => {{
      e.preventDefault();
      dropZone.classList.remove("dragover");
      if (e.dataTransfer.files.length > 0) handleImageFile(e.dataTransfer.files[0]);
    }});
    imageInput.addEventListener("change", () => {{
      if (imageInput.files.length > 0) handleImageFile(imageInput.files[0]);
    }});

    async function sendBase64Predict(imageBase64, mimeType, imgSource) {{
      statusMsg.textContent = "Scanning image...";
      const country = countrySelect.value ? countrySelect.value : null;
      const resp = await fetch("/v1/predict", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          image_base64: imageBase64,
          mime_type: mimeType,
          country_code: country,
        }}),
      }});
      const data = await resp.json();
      if (!resp.ok) {{
        statusMsg.textContent = `Error ${{resp.status}}: ${{data.message || "Scan failed"}}`;
        rawJson.textContent = JSON.stringify(data, null, 2);
        return;
      }}
      renderImageResult(data, imgSource);
      await checkWatchlistMatches(data.plates || []);
      loadAuditSummary();
      loadRecentAudit();
      loadActiveLearningQueue();
    }}

    async function readSelectedImagePayload() {{
      const allowed = ["image/png", "image/jpeg", "image/webp"];
      const dataUrl = await new Promise((resolve) => {{
        const r = new FileReader();
        r.onload = () => resolve(r.result);
        r.readAsDataURL(selectedImageFile);
      }});
      const img = await new Promise((resolve) => {{
        const i = new Image();
        i.onload = () => resolve(i);
        i.src = dataUrl;
      }});
      let mime = allowed.includes(selectedImageFile.type) ? selectedImageFile.type : "image/png";
      let base64Payload = String(dataUrl).split(",")[1];
      if (!allowed.includes(selectedImageFile.type)) {{
        const temp = document.createElement("canvas");
        temp.width = img.naturalWidth;
        temp.height = img.naturalHeight;
        temp.getContext("2d").drawImage(img, 0, 0);
        base64Payload = temp.toDataURL("image/png").split(",")[1];
        mime = "image/png";
      }}
      return {{ base64Payload, mime, img }};
    }}

    scanImageBtn.addEventListener("click", async () => {{
      if (!selectedImageFile) {{
        statusMsg.textContent = "Please choose an image file first.";
        return;
      }}
      const {{ base64Payload, mime, img }} = await readSelectedImagePayload();
      await sendBase64Predict(base64Payload, mime, img);
    }});

    redactImageBtn.addEventListener("click", async () => {{
      if (!selectedImageFile) {{
        statusMsg.textContent = "Please choose an image file first.";
        return;
      }}
      statusMsg.textContent = "Redacting plates...";
      const {{ base64Payload, mime }} = await readSelectedImagePayload();
      const country = countrySelect.value ? countrySelect.value : null;
      const resp = await fetch("/v1/privacy/redact", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          image_base64: base64Payload,
          mime_type: mime,
          country_code: country,
          mode: redactMode.value,
        }}),
      }});
      const data = await resp.json();
      if (!resp.ok) {{
        statusMsg.textContent = `Error ${{resp.status}}: ${{data.message || "Redaction failed"}}`;
        rawJson.textContent = JSON.stringify(data, null, 2);
        return;
      }}
      lastRedactedDataUrl = `data:image/png;base64,${{data.redacted_image_base64}}`;
      const redactedImg = await new Promise((resolve) => {{
        const i = new Image();
        i.onload = () => resolve(i);
        i.src = lastRedactedDataUrl;
      }});
      previewCanvas.width = redactedImg.naturalWidth;
      previewCanvas.height = redactedImg.naturalHeight;
      ctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
      ctx.drawImage(redactedImg, 0, 0);
      rawJson.textContent = JSON.stringify(
        {{ ...data, redacted_image_base64: "(base64 png omitted)" }},
        null,
        2
      );
      statusMsg.textContent = `Redacted ${{data.redacted_count}} plate(s) (${{data.mode}}).`;
      downloadRedactedBtn.classList.remove("hidden");
    }});

    downloadRedactedBtn.addEventListener("click", () => {{
      if (!lastRedactedDataUrl) return;
      const a = document.createElement("a");
      a.href = lastRedactedDataUrl;
      a.download = "redacted_plate.png";
      a.click();
    }});

    scanVideoBtn.addEventListener("click", async () => {{
      if (!videoInput.files || videoInput.files.length === 0) {{
        statusMsg.textContent = "Please select a video file first.";
        return;
      }}
      const file = videoInput.files[0];
      const maxFrames = Math.min(16, Math.max(1, parseInt(maxVideoFramesInput.value || "8", 10)));
      const objectUrl = URL.createObjectURL(file);
      hiddenVideo.src = objectUrl;
      await new Promise((resolve) => {{
        hiddenVideo.onloadedmetadata = () => resolve();
      }});
      const duration = Math.max(hiddenVideo.duration || 1.0, 0.2);
      const offscreen = document.createElement("canvas");
      offscreen.width = hiddenVideo.videoWidth || 640;
      offscreen.height = hiddenVideo.videoHeight || 360;
      const octx = offscreen.getContext("2d");
      const country = countrySelect.value ? countrySelect.value : null;
      const frames = [];
      for (let i = 0; i < maxFrames; i++) {{
        const targetTime = maxFrames === 1 ? 0 : (duration * 0.9 * i) / (maxFrames - 1);
        hiddenVideo.currentTime = targetTime;
        await new Promise((resolve) => {{
          hiddenVideo.onseeked = () => resolve();
        }});
        octx.drawImage(hiddenVideo, 0, 0, offscreen.width, offscreen.height);
        if (i === 0) {{
          previewCanvas.width = offscreen.width;
          previewCanvas.height = offscreen.height;
          ctx.drawImage(offscreen, 0, 0);
        }}
        const b64 = offscreen.toDataURL("image/png").split(",")[1];
        frames.push({{ image_base64: b64, mime_type: "image/png", country_code: country }});
        statusMsg.textContent = `Sampling frame ${{i + 1}}/${{maxFrames}}...`;
      }}
      URL.revokeObjectURL(objectUrl);
      statusMsg.textContent = "Running video inference...";
      const resp = await fetch("/v1/predict/video", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ frames: frames, fps: 10.0 }}),
      }});
      const data = await resp.json();
      if (!resp.ok) {{
        statusMsg.textContent = `Error ${{resp.status}}: ${{data.message || "Video scan failed"}}`;
        rawJson.textContent = JSON.stringify(data, null, 2);
        return;
      }}
      renderVideoResult(data);
    }});

    startCamBtn.addEventListener("click", async () => {{
      try {{
        mediaStream = await navigator.mediaDevices.getUserMedia({{ video: true }});
        webcamVideo.srcObject = mediaStream;
        statusMsg.textContent = "Camera started. Click Capture and Scan.";
      }} catch (_err) {{
        statusMsg.textContent = "Unable to access camera in browser.";
      }}
    }});

    function stopAutoScan() {{
      if (autoScanTimer !== null) {{
        clearInterval(autoScanTimer);
        autoScanTimer = null;
      }}
      autoCamBtn.textContent = "Start Auto-Scan";
    }}

    stopCamBtn.addEventListener("click", () => {{
      stopAutoScan();
      if (mediaStream) {{
        mediaStream.getTracks().forEach((t) => t.stop());
        mediaStream = null;
        webcamVideo.srcObject = null;
        statusMsg.textContent = "Camera stopped.";
      }}
    }});

    async function captureAndScanFrame() {{
      if (!webcamVideo.videoWidth || scanBusy) return;
      scanBusy = true;
      try {{
        previewCanvas.width = webcamVideo.videoWidth;
        previewCanvas.height = webcamVideo.videoHeight;
        ctx.drawImage(webcamVideo, 0, 0);
        const b64 = previewCanvas.toDataURL("image/png").split(",")[1];
        await sendBase64Predict(b64, "image/png", previewCanvas);
      }} finally {{
        scanBusy = false;
      }}
    }}

    captureCamBtn.addEventListener("click", async () => {{
      if (!webcamVideo.videoWidth) {{
        statusMsg.textContent = "Start camera before capturing.";
        return;
      }}
      await captureAndScanFrame();
    }});

    autoCamBtn.addEventListener("click", () => {{
      if (autoScanTimer !== null) {{
        stopAutoScan();
        statusMsg.textContent = "Auto-scan paused.";
        return;
      }}
      if (!webcamVideo.videoWidth) {{
        statusMsg.textContent = "Start camera before auto-scanning.";
        return;
      }}
      const ms = Math.min(10000, Math.max(300, parseInt(camIntervalMs.value || "1500", 10)));
      autoCamBtn.textContent = "Stop Auto-Scan";
      autoScanTimer = setInterval(captureAndScanFrame, ms);
      statusMsg.textContent = `Auto-scan active every ${{ms}} ms.`;
    }});

    addWlBtn.addEventListener("click", async () => {{
      const plate = (wlPlate.value || "").trim();
      if (plate.length < 2) {{
        statusMsg.textContent = "Enter at least 2 characters for watchlist plate.";
        return;
      }}
      const country = countrySelect.value || "TR";
      const resp = await fetch("/v1/watchlist/entry", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          plate_text: plate,
          country_code: country,
          category: wlCategory.value,
          note: (wlNote.value || "").trim(),
        }}),
      }});
      if (resp.ok) {{
        wlPlate.value = "";
        wlNote.value = "";
        await loadWatchlist();
      }}
    }});

    exportAuditCsvBtn.addEventListener("click", () => {{
      const rows = ["timestamp_epoch_ms,country_code,plate_texts,confidences,latency_ms,cached"];
      for (const rec of lastAuditRecords) {{
        const plates = `"${{(rec.plate_texts || []).join(";")}}"`;
        const confs = `"${{(rec.confidences || []).join(";")}}"`;
        rows.push(
          `${{rec.timestamp_epoch_ms}},${{rec.country_code}},${{plates}},`
          + `${{confs}},${{rec.latency_ms}},${{rec.cached}}`
        );
      }}
      const blob = new Blob([rows.join("\\n")], {{ type: "text/csv;charset=utf-8;" }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "plate_audit_scans.csv";
      a.click();
      URL.revokeObjectURL(url);
    }});

    refreshWlBtn.addEventListener("click", loadWatchlist);
    refreshAuditBtn.addEventListener("click", () => {{
      loadAuditSummary();
      searchAuditScans();
    }});
    checkQualityBtn.addEventListener("click", async () => {{
      if (!selectedImageFile) {{
        qualityBanner.textContent = "Select an image first to check quality.";
        return;
      }}
      const {{ base64Payload, mime }} = await readSelectedImagePayload();
      const resp = await fetch("/v1/quality/assess", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ image_base64: base64Payload, mime_type: mime }}),
      }});
      const q = await resp.json();
      if (!resp.ok) {{
        qualityBanner.textContent = `Quality error: ${{q.message || resp.status}}`;
        return;
      }}
      const issuesText = (q.issues || []).join(", ") || "none";
      qualityBanner.textContent =
        `Quality: ${{Math.round(q.quality_score * 100)}}%`
        + ` | Brightness: ${{q.mean_brightness.toFixed(1)}}`
        + ` | Sharpness: ${{q.sharpness_gradient.toFixed(1)}}`
        + ` | Issues: ${{issuesText}}`;
    }});
    annotateImageBtn.addEventListener("click", async () => {{
      if (!selectedImageFile) {{
        statusMsg.textContent = "Please choose an image file first.";
        return;
      }}
      statusMsg.textContent = "Generating annotated PNG...";
      const {{ base64Payload, mime }} = await readSelectedImagePayload();
      const country = countrySelect.value ? countrySelect.value : null;
      const resp = await fetch("/v1/predict/annotated", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          image_base64: base64Payload,
          mime_type: mime,
          country_code: country,
        }}),
      }});
      const data = await resp.json();
      if (!resp.ok) {{
        statusMsg.textContent = `Error ${{resp.status}}: ${{data.message || "Annotate failed"}}`;
        return;
      }}
      const dataUrl = `data:image/png;base64,${{data.annotated_image_base64}}`;
      const annImg = await new Promise((resolve) => {{
        const i = new Image();
        i.onload = () => resolve(i);
        i.src = dataUrl;
      }});
      previewCanvas.width = annImg.naturalWidth;
      previewCanvas.height = annImg.naturalHeight;
      ctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
      ctx.drawImage(annImg, 0, 0);
      const a = document.createElement("a");
      a.href = dataUrl;
      a.download = "annotated_plate.png";
      a.click();
      statusMsg.textContent = `Exported annotated PNG (${{(data.plates || []).length}} plates).`;
      loadAuditSummary();
      loadRecentAudit();
      loadActiveLearningQueue();
    }});
    validatePlateBtn.addEventListener("click", async () => {{
      const raw = (validatorPlateInput.value || "").trim();
      if (!raw) {{
        validatorResult.textContent = "Enter a plate text to validate.";
        return;
      }}
      const resp = await fetch("/v1/profiles/validate", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{
          plate_text: raw,
          country_code: countrySelect.value || "TR",
        }}),
      }});
      const data = await resp.json();
      validatorResult.textContent = resp.ok
        ? `[${{data.country_code}}] ${{data.corrected_text}} (valid: ${{data.is_valid_format}})`
        : `Validation error: ${{data.message || resp.status}}`;
    }});
    detectCountryBtn.addEventListener("click", async () => {{
      const raw = (validatorPlateInput.value || "").trim();
      if (!raw) {{
        validatorResult.textContent = "Enter a plate text to auto-detect.";
        return;
      }}
      const resp = await fetch("/v1/profiles/detect", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ plate_text: raw }}),
      }});
      const data = await resp.json();
      validatorResult.textContent = resp.ok
        ? `Detected: ${{data.country_code}} -> ${{data.corrected_text}}`
        + ` (valid: ${{data.is_valid_format}})`
        : `Detect error: ${{data.message || resp.status}}`;
    }});
    async function loadActiveLearningQueue() {{
      try {{
        const resp = await fetch("/v1/active-learning/queue?limit=10");
        if (!resp.ok) {{
          alQueueList.textContent = "Active learning queue unavailable.";
          return;
        }}
        const data = await resp.json();
        alQueueSummary.textContent = `Queued: ${{data.total_enqueued}} (showing ${{data.count}})`;
        const candidates = data.candidates || [];
        if (candidates.length === 0) {{
          alQueueList.textContent = "No hard examples queued.";
          return;
        }}
        alQueueList.innerHTML = candidates
          .map((c) => {{
            const reasons = (c.reasons || []).join(", ");
            const score = (c.priority_score || 0).toFixed(2);
            return (
              `<div class="audit-item"><strong>${{c.plate_text || "(empty)"}}</strong>`
              + ` | ${{c.country_code}} | score: ${{score}} | ${{reasons}}</div>`
            );
          }})
          .join("");
      }} catch (_err) {{
        alQueueList.textContent = "Failed to load active learning queue.";
      }}
    }}

    downloadServerCsvBtn.addEventListener("click", () => {{
      const a = document.createElement("a");
      a.href = "/v1/audit/export.csv?limit=500";
      a.download = "plate_audit_export.csv";
      a.click();
    }});
    pruneAuditBtn.addEventListener("click", async () => {{
      const cutoff = Date.now() + 1000;
      const resp = await fetch(`/v1/audit/prune?older_than_epoch_ms=${{cutoff}}`, {{
        method: "DELETE",
      }});
      if (resp.ok) {{
        const data = await resp.json();
        statusMsg.textContent = `Pruned ${{data.deleted_count}} audit record(s).`;
        loadAuditSummary();
        loadRecentAudit();
      }}
    }});
    refreshAlBtn.addEventListener("click", loadActiveLearningQueue);
    clearAlBtn.addEventListener("click", async () => {{
      const resp = await fetch("/v1/active-learning/queue", {{ method: "DELETE" }});
      if (resp.ok) {{
        const data = await resp.json();
        statusMsg.textContent = `Cleared ${{data.cleared_count}} active learning candidate(s).`;
        await loadActiveLearningQueue();
      }}
    }});
    searchAuditBtn.addEventListener("click", searchAuditScans);
    clearAuditSearchBtn.addEventListener("click", () => {{
      auditSearchPlate.value = "";
      loadRecentAudit();
    }});
    checkReadiness();
    loadServiceInfo();
    loadWatchlist();
    loadAuditSummary();
    loadRecentAudit();
    loadActiveLearningQueue();
  </script>
</body>
</html>
"""


__all__ = [
    "DEFAULT_UI_COUNTRY_CODES",
    "render_scanner_html",
]
