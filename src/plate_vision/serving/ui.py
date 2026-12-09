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
      --bg: #f7f8fa;
      --surface: #ffffff;
      --surface-subtle: #f3f4f6;
      --surface-hover: #f9fafb;
      --border: #e5e7eb;
      --border-strong: #d1d5db;
      --ink: #111827;
      --muted: #6b7280;
      --brand: #111827;
      --accent: #4f46e5;
      --accent-soft: rgba(79, 70, 229, 0.14);
      --ok-bg: #ecfdf5;
      --ok-ink: #047857;
      --warn-bg: #fffbeb;
      --warn-ink: #b45309;
      --err-bg: #fef2f2;
      --err-ink: #b91c1c;
      --radius: 12px;
      --shadow: 0 1px 2px rgba(15, 23, 42, 0.04), 0 6px 20px rgba(15, 23, 42, 0.03);
    }}
    * {{ box-sizing: border-box; }}
    html, body {{
      margin: 0;
      padding: 0;
      max-width: 100%;
      overflow-x: hidden;
    }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter",
        "Segoe UI", Roboto, sans-serif;
      background: var(--bg);
      color: var(--ink);
      line-height: 1.5;
      min-height: 100vh;
      -webkit-font-smoothing: antialiased;
    }}
    header {{
      position: sticky;
      top: 0;
      z-index: 20;
      min-height: 58px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 28px;
      background: rgba(255, 255, 255, 0.94);
      backdrop-filter: blur(10px);
      border-bottom: 1px solid var(--border);
    }}
    .brand {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
    }}
    .brand-logo {{
      width: 30px;
      height: 30px;
      border-radius: 8px;
      background: #111827;
      color: #ffffff;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-weight: 800;
      font-size: 0.78rem;
      letter-spacing: 0.04em;
    }}
    .brand h1 {{
      margin: 0;
      font-size: 1rem;
      font-weight: 700;
      letter-spacing: -0.02em;
      color: var(--ink);
    }}
    .version-tag {{
      font-size: 0.78rem;
      font-weight: 500;
      color: var(--muted);
    }}
    .badge {{
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 600;
      background: var(--surface-subtle);
      color: var(--muted);
      border: 1px solid var(--border);
      font-variant-numeric: tabular-nums;
    }}
    .status-pill {{
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 600;
    }}
    .status-ok {{ background: var(--ok-bg); color: var(--ok-ink); }}
    .status-warn {{ background: var(--warn-bg); color: var(--warn-ink); }}
    .view-nav {{
      display: inline-flex;
      gap: 4px;
      padding: 4px;
      border-radius: 10px;
      background: var(--surface-subtle);
      border: 1px solid var(--border);
      flex-wrap: wrap;
    }}
    .view-nav-btn {{
      padding: 6px 14px;
      border-radius: 7px;
      border: none;
      background: transparent;
      color: var(--muted);
      font-size: 0.84rem;
      font-weight: 600;
      cursor: pointer;
      transition: background 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
    }}
    .view-nav-btn.active {{
      background: var(--surface);
      color: var(--ink);
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
    }}
    .nav-actions {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }}
    a.btn-link {{
      color: var(--muted);
      text-decoration: none;
      font-size: 0.82rem;
      font-weight: 600;
      padding: 5px 10px;
      border-radius: 8px;
      border: 1px solid transparent;
      transition: color 0.15s ease, background 0.15s ease;
    }}
    a.btn-link:hover {{
      color: var(--ink);
      background: var(--surface-subtle);
    }}
    main.dashboard {{
      max-width: 1320px;
      margin: 24px auto 40px;
      padding: 0 24px;
      display: flex;
      flex-direction: column;
      gap: 20px;
    }}
    .view-panel {{
      display: flex;
      flex-direction: column;
      gap: 20px;
    }}
    .view-panel.hidden {{ display: none; }}
    .kpi-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      overflow: hidden;
    }}
    .kpi-card {{
      padding: 14px 20px;
      border-right: 1px solid var(--border);
    }}
    .kpi-card:last-child {{ border-right: none; }}
    .kpi-label {{
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      font-weight: 600;
    }}
    .kpi-value {{
      margin-top: 4px;
      font-size: 1.4rem;
      font-weight: 700;
      color: var(--ink);
      font-variant-numeric: tabular-nums;
      letter-spacing: -0.02em;
    }}
    .kpi-sub {{
      margin-top: 2px;
      font-size: 0.76rem;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
    }}
    .workspace-grid {{
      display: grid;
      grid-template-columns: 1.45fr 1fr;
      gap: 24px;
      align-items: start;
    }}
    .modules-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 24px;
      align-items: start;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 22px;
      box-shadow: var(--shadow);
    }}
    .card-header {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin-bottom: 16px;
      padding-bottom: 12px;
      border-bottom: 1px solid var(--border);
    }}
    .card-header h2, .card-header h3 {{
      margin: 0;
      font-size: 0.98rem;
      font-weight: 700;
      letter-spacing: -0.015em;
      color: var(--ink);
    }}
    .tabs {{
      display: inline-flex;
      gap: 4px;
      padding: 4px;
      border-radius: 9px;
      background: var(--surface-subtle);
      border: 1px solid var(--border);
      flex-wrap: wrap;
    }}
    .tab-btn {{
      padding: 6px 13px;
      border-radius: 6px;
      border: none;
      background: transparent;
      color: var(--muted);
      cursor: pointer;
      font-weight: 600;
      font-size: 0.83rem;
      transition: background 0.15s ease, color 0.15s ease, box-shadow 0.15s ease;
    }}
    .tab-btn.active {{
      background: var(--surface);
      color: var(--ink);
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
    }}
    .controls-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      margin-bottom: 14px;
    }}
    label {{
      font-size: 0.78rem;
      font-weight: 600;
      color: var(--muted);
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}
    select, input[type="number"], input[type="text"] {{
      padding: 8px 11px;
      border-radius: 8px;
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
      font-size: 0.86rem;
      outline: none;
      transition: border-color 0.15s ease, box-shadow 0.15s ease;
    }}
    select:focus, input[type="number"]:focus, input[type="text"]:focus {{
      border-color: var(--accent);
      box-shadow: 0 0 0 3px var(--accent-soft);
    }}
    .alert-banner {{
      padding: 10px 14px;
      border-radius: 10px;
      border: 1px solid #fecaca;
      background: var(--err-bg);
      color: var(--err-ink);
      font-weight: 600;
      font-size: 0.86rem;
      margin-bottom: 12px;
    }}
    button.primary, button.secondary, button.danger {{
      padding: 8px 15px;
      border-radius: 8px;
      font-weight: 600;
      font-size: 0.84rem;
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease, opacity 0.15s ease;
    }}
    button.primary {{
      border: 1px solid #111827;
      background: var(--brand);
      color: #ffffff;
    }}
    button.primary:hover {{ background: #1f2937; }}
    button.secondary {{
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
    }}
    button.secondary:hover {{ background: var(--surface-hover); }}
    button.danger {{
      border: 1px solid #fecaca;
      background: var(--surface);
      color: var(--err-ink);
    }}
    button.danger:hover {{ background: var(--err-bg); }}
    .drop-zone {{
      border: 1.5px dashed var(--border-strong);
      border-radius: 10px;
      padding: 26px 18px;
      text-align: center;
      cursor: pointer;
      background: var(--surface-hover);
      transition: border-color 0.15s ease, background 0.15s ease;
      margin-bottom: 14px;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 6px;
    }}
    .drop-zone p {{
      margin: 0;
      font-size: 0.88rem;
      font-weight: 600;
      color: var(--ink);
    }}
    .drop-zone small {{
      color: var(--muted);
      font-size: 0.77rem;
    }}
    .drop-zone.dragover, .drop-zone:hover {{
      border-color: var(--accent);
      background: #f5f7ff;
    }}
    .canvas-frame {{
      background: var(--surface-subtle);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px;
      margin-top: 8px;
    }}
    canvas {{
      width: 100%;
      max-height: 400px;
      object-fit: contain;
      display: block;
      border-radius: 6px;
    }}
    video {{
      width: 100%;
      max-height: 280px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: #111827;
    }}
    .hidden {{ display: none; }}
    .plate-card {{
      border: 1px solid var(--border);
      background: var(--surface-hover);
      border-radius: 10px;
      padding: 12px 14px;
      margin-bottom: 10px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
    }}
    .plate-visual {{
      display: inline-flex;
      align-items: stretch;
      border: 1.5px solid #1f2937;
      border-radius: 6px;
      overflow: hidden;
      background: #ffffff;
      box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
      margin-bottom: 6px;
    }}
    .plate-eu-band {{
      width: 24px;
      background: #1d4ed8;
      color: #ffffff;
      font-size: 0.65rem;
      font-weight: 800;
      display: flex;
      align-items: flex-end;
      justify-content: center;
      padding-bottom: 4px;
      letter-spacing: 0.02em;
    }}
    .plate-number {{
      padding: 4px 12px;
      font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
      font-size: 1.2rem;
      font-weight: 800;
      letter-spacing: 0.08em;
      color: #111827;
      font-variant-numeric: tabular-nums;
    }}
    .conf-track {{
      width: 82px;
      height: 5px;
      border-radius: 999px;
      background: #e5e7eb;
      margin-top: 6px;
      overflow: hidden;
    }}
    .conf-fill {{
      height: 100%;
      background: #111827;
      border-radius: 999px;
    }}
    .meta {{
      font-size: 0.8rem;
      color: var(--muted);
    }}
    .scroll-list {{
      max-height: 240px;
      overflow-y: auto;
      padding-right: 4px;
    }}
    .audit-item {{
      border-bottom: 1px solid var(--border);
      padding: 9px 0;
      font-size: 0.84rem;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
    }}
    .audit-item:last-child {{ border-bottom: none; }}
    .cat-pill {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.7rem;
      font-weight: 700;
      text-transform: uppercase;
      background: var(--surface-subtle);
      color: var(--ink);
      margin-left: 6px;
    }}
    .cat-stolen, .cat-blocklist {{ background: var(--err-bg); color: var(--err-ink); }}
    .cat-vip {{ background: var(--warn-bg); color: var(--warn-ink); }}
    .cat-allowlist {{ background: var(--ok-bg); color: var(--ok-ink); }}
    details.tools-drawer, details.json-drawer {{
      margin-top: 12px;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: var(--surface-hover);
      padding: 8px 12px;
    }}
    details.tools-drawer summary, details.json-drawer summary {{
      cursor: pointer;
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--muted);
    }}
    details.tools-drawer .controls-row {{ margin-top: 10px; margin-bottom: 4px; }}
    pre {{
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      max-height: 220px;
      font-size: 0.78rem;
      color: var(--ink);
      margin: 10px 0 4px;
    }}
    .telemetry-strip {{
      margin-top: 14px;
      padding-top: 12px;
      border-top: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }}
    @media (max-width: 1024px) {{
      .kpi-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
      .kpi-card {{ border-bottom: 1px solid var(--border); }}
      .workspace-grid {{ grid-template-columns: 1fr; }}
    }}
    @media (max-width: 900px) {{
      .modules-grid {{ grid-template-columns: 1fr; }}
    }}
    @media (max-width: 600px) {{
      header {{ padding: 12px 16px; }}
      main.dashboard {{ padding: 0 14px; margin: 16px auto 28px; }}
      .kpi-grid {{ grid-template-columns: 1fr; }}
      .kpi-card {{ border-right: none; }}
      .card {{ padding: 16px; }}
      .controls-row {{ flex-direction: column; align-items: stretch; }}
      .controls-row label, select, input[type="text"], input[type="number"],
      button.primary, button.secondary, button.danger {{
        width: 100%;
        min-height: 40px;
      }}
      canvas {{ max-height: 260px; }}
    }}
  </style>
</head>
<body>
  <header>
    <div class="brand">
      <span class="brand-logo" aria-hidden="true">PV</span>
      <h1>{safe_title}</h1>
      <span class="version-tag">v{safe_version}</span>
      <span id="readyPill" class="status-pill status-warn">Checking...</span>
    </div>
    <nav class="view-nav" aria-label="Workspace views">
      <button type="button" class="view-nav-btn active" data-view="scannerView">Scanner</button>
      <button type="button" class="view-nav-btn" data-view="operationsView">
        History &amp; Watchlist
      </button>
      <button type="button" class="view-nav-btn" data-view="toolsView">Tools &amp; System</button>
    </nav>
    <div class="nav-actions">
      <span id="runtimeInfoBadge" class="badge">Backend: ...</span>
      <a class="btn-link" href="/docs" target="_blank" rel="noopener">API Docs</a>
      <a class="btn-link" href="/metrics" target="_blank" rel="noopener">Metrics</a>
    </div>
  </header>

  <main class="dashboard">
    <section id="kpiBar" class="kpi-grid">
      <div class="kpi-card">
        <div class="kpi-label">Total Scans</div>
        <div id="kpiTotalScans" class="kpi-value">0</div>
        <div id="kpiUniquePlates" class="kpi-sub">0 unique plates</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Mean Latency</div>
        <div id="kpiAvgLatency" class="kpi-value">0.0 ms</div>
        <div id="kpiCacheRate" class="kpi-sub">Cache: --</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Watchlist Entries</div>
        <div id="kpiWatchlistCount" class="kpi-value">0</div>
        <div class="kpi-sub">Active rules</div>
      </div>
      <div class="kpi-card">
        <div class="kpi-label">Active Learning</div>
        <div id="kpiAlQueued" class="kpi-value">0</div>
        <div id="kpiCountriesCount" class="kpi-sub">Countries: --</div>
      </div>
    </section>

    <div id="scannerView" class="view-panel">
      <section class="workspace-grid">
        <div class="card">
          <div class="card-header">
            <div class="tabs">
              <button type="button" class="tab-btn active" data-tab="imageTab">Image Scan</button>
              <button type="button" class="tab-btn" data-tab="videoTab">Video Scan</button>
              <button type="button" class="tab-btn" data-tab="cameraTab">Webcam</button>
            </div>
            <label>
              Country Profile
              <select id="countryCode">
                {options_html}
              </select>
            </label>
          </div>

          <div id="imageTab" class="tab-panel">
            <div id="dropZone" class="drop-zone">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#4f46e5"
                stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                <polyline points="17 8 12 3 7 8" />
                <line x1="12" y1="3" x2="12" y2="15" />
              </svg>
              <p>Drop a vehicle image here or click to select</p>
              <small>Supports PNG, JPG, and WEBP</small>
              <input
                id="imageInput"
                type="file"
                accept="image/png,image/jpeg,image/webp"
                class="hidden"
              >
            </div>
            <div class="controls-row">
              <button id="scanImageBtn" type="button" class="primary">Scan Selected Image</button>
              <span id="qualityBanner" class="meta"></span>
            </div>
            <details class="tools-drawer">
              <summary>More Tools (Quality, Annotation &amp; Redaction)</summary>
              <div class="controls-row">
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
            </details>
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

          <div class="canvas-frame">
            <canvas id="previewCanvas" width="640" height="360"></canvas>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h2>Scan Results</h2>
          </div>
          <div id="wlAlertBanner" class="alert-banner hidden"></div>
          <div id="statusMsg" class="meta">Select an image, video, or camera frame to scan.</div>
          <div id="platesContainer" style="margin-top: 14px;"></div>
          <details class="json-drawer">
            <summary>Raw JSON Response</summary>
            <pre id="rawJson">{{}}</pre>
          </details>
        </div>
      </section>
    </div>

    <div id="operationsView" class="view-panel hidden">
      <section class="modules-grid">
        <div class="card">
          <div class="card-header">
            <h3>Recent Audit Scans</h3>
            <div class="controls-row" style="margin: 0;">
              <button id="exportAuditCsvBtn" type="button" class="secondary">Export CSV</button>
              <button id="downloadServerCsvBtn" type="button" class="secondary">Server CSV</button>
              <button id="pruneAuditBtn" type="button" class="danger">Prune All</button>
              <button id="refreshAuditBtn" type="button" class="secondary">Refresh</button>
            </div>
          </div>
          <div id="auditSummaryStrip" class="meta" style="margin-bottom: 10px;">
            Total: 0 | Unique: 0 | Avg latency: 0.0 ms
          </div>
          <div class="controls-row">
            <input id="auditSearchPlate" type="text" placeholder="Search plate (e.g. 34ABC)">
            <button id="searchAuditBtn" type="button" class="secondary">Search</button>
            <button id="clearAuditSearchBtn" type="button" class="secondary">Clear</button>
          </div>
          <div id="auditList" class="meta scroll-list">Loading...</div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3>Watchlist Management</h3>
            <button id="refreshWlBtn" type="button" class="secondary">Refresh</button>
          </div>
          <div class="controls-row">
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
          <div id="wlList" class="meta scroll-list">Loading watchlist...</div>
        </div>
      </section>
    </div>

    <div id="toolsView" class="view-panel hidden">
      <section class="modules-grid">
        <div class="card">
          <div class="card-header">
            <h3>Active Learning Queue</h3>
            <div class="controls-row" style="margin: 0;">
              <button id="refreshAlBtn" type="button" class="secondary">Refresh</button>
              <button id="clearAlBtn" type="button" class="danger">Clear Queue</button>
            </div>
          </div>
          <div id="alQueueSummary" class="meta" style="margin-bottom: 10px;">Queued: 0</div>
          <div id="alQueueList" class="meta scroll-list">No hard examples queued.</div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3>Plate Format Validator &amp; Telemetry</h3>
          </div>
          <div class="controls-row">
            <input id="validatorPlateInput" type="text" placeholder="34 A8C 123">
            <button id="validatePlateBtn" type="button" class="secondary">Validate</button>
            <button id="detectCountryBtn" type="button" class="primary">Auto-Detect Country</button>
          </div>
          <div id="validatorResult" class="meta" style="margin-bottom: 8px;"></div>
          <div class="telemetry-strip">
            <span id="runtimeMetricsStrip" class="meta">Requests: 0 | Cache: disabled</span>
            <button id="clearCacheBtn" type="button" class="secondary">Clear Cache</button>
          </div>
        </div>
      </section>
    </div>
  </main>

  <script>
    const readyPill = document.getElementById("readyPill");
    const runtimeInfoBadge = document.getElementById("runtimeInfoBadge");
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

    document.querySelectorAll(".view-nav-btn").forEach((btn) => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".view-nav-btn").forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".view-panel").forEach((p) => p.classList.add("hidden"));
        btn.classList.add("active");
        document.getElementById(btn.dataset.view).classList.remove("hidden");
      }});
    }});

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
        kpiCountriesCount.textContent = `Countries: ${{info.registered_countries_count}}`;
      }} catch (_err) {{}}
    }}

    async function loadRuntimeTelemetry() {{
      try {{
        const [metricsResp, cacheResp] = await Promise.all([
          fetch("/v1/metrics/summary"),
          fetch("/v1/cache/stats"),
        ]);
        let reqText = "Requests: 0";
        if (metricsResp.ok) {{
          const m = await metricsResp.json();
          reqText = `Requests: ${{m.requests_total}} | Errors: ${{m.errors_total}}`;
        }}
        let cacheText = "Cache: disabled";
        if (cacheResp.ok) {{
          const c = await cacheResp.json();
          if (c.enabled) {{
            const pct = Math.round((c.hit_rate || 0) * 100);
            cacheText = `Cache: ${{c.size}}/${{c.max_entries}} (${{pct}}% hit)`;
            kpiCacheRate.textContent = `Cache hit: ${{pct}}%`;
          }} else {{
            kpiCacheRate.textContent = "Cache: disabled";
          }}
        }}
        runtimeMetricsStrip.textContent = `${{reqText}} | ${{cacheText}}`;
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
            `<div class="audit-item"><span><strong>${{text}}</strong>`
            + ` | ${{rec.country_code}}</span>`
            + `<span class="meta">${{ms}} ms | cached: ${{rec.cached}}</span></div>`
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
        kpiTotalScans.textContent = String(data.total_records || 0);
        kpiUniquePlates.textContent = `${{data.unique_plates || 0}} unique plates`;
        kpiAvgLatency.textContent = `${{avgMs}} ms`;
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
        kpiWatchlistCount.textContent = String(entries.length);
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
              `<div class="audit-item">`
              + `<span><strong>${{e.plate_text}}</strong>`
              + `<span class="cat-pill cat-${{e.category}}">${{e.category}}</span>`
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
        ctx.strokeStyle = "#16a34a";
        ctx.strokeRect(b.x_min, b.y_min, b.x_max - b.x_min, b.y_max - b.y_min);
        const label = `${{p.plate_text}} (${{Math.round(p.combined_confidence * 100)}}%)`;
        const textWidth = ctx.measureText(label).width + 10;
        const labelY = Math.max(20, b.y_min - 6);
        ctx.fillStyle = "rgba(17, 24, 39, 0.9)";
        ctx.fillRect(b.x_min, labelY - 20, textWidth, 24);
        ctx.fillStyle = "#ffffff";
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
      platesContainer.innerHTML = plates.map((p) => {{
        const pct = Math.round(p.combined_confidence * 100);
        const code = p.country_code || "TR";
        return `
        <div class="plate-card">
          <div>
            <div class="plate-visual">
              <span class="plate-eu-band">${{code}}</span>
              <span class="plate-number">${{p.plate_text}}</span>
            </div>
            <div class="meta">
              Raw: ${{p.raw_text}} | Valid: ${{p.is_valid_format}}
            </div>
          </div>
          <div style="text-align:right;">
            <span class="badge">${{pct}}%</span>
            <div class="conf-track"><div class="conf-fill" style="width:${{pct}}%"></div></div>
          </div>
        </div>
      `;
      }}).join("");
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
      platesContainer.innerHTML = tracks.map((t) => {{
        const pct = Math.round(t.consensus_confidence * 100);
        return `
        <div class="plate-card">
          <div>
            <div class="plate-visual">
              <span class="plate-eu-band">#${{t.track_id}}</span>
              <span class="plate-number">${{t.consensus_text}}</span>
            </div>
            <div class="meta">
              Votes: ${{t.vote_count}} | Agreement: ${{Math.round(t.agreement_ratio * 100)}}%
            </div>
          </div>
          <div style="text-align:right;">
            <span class="badge">${{pct}}%</span>
            <div class="conf-track"><div class="conf-fill" style="width:${{pct}}%"></div></div>
          </div>
        </div>
      `;
      }}).join("");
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
      loadRuntimeTelemetry();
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
      loadRuntimeTelemetry();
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
      loadRuntimeTelemetry();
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
        kpiAlQueued.textContent = String(data.total_enqueued || 0);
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
              `<div class="audit-item"><span><strong>${{c.plate_text || "(empty)"}}</strong>`
              + ` | ${{c.country_code}} | ${{reasons}}</span>`
              + `<span class="badge">${{score}}</span></div>`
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
    clearCacheBtn.addEventListener("click", async () => {{
      const resp = await fetch("/v1/cache", {{ method: "DELETE" }});
      if (resp.ok) {{
        const data = await resp.json();
        statusMsg.textContent = `Cleared ${{data.cleared_entries}} cached inference item(s).`;
        await loadRuntimeTelemetry();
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
    loadRuntimeTelemetry();
  </script>
</body>
</html>
"""


__all__ = [
    "DEFAULT_UI_COUNTRY_CODES",
    "render_scanner_html",
]
