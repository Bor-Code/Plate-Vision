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
      --bg: #dfe5ee;
      --header-bg: #0f172a;
      --header-border: #2563eb;
      --surface: #ffffff;
      --surface-header: #f1f5f9;
      --surface-subtle: #e9eef5;
      --surface-hover: #f8fafc;
      --stage-bg: #0f172a;
      --border: #cbd5e1;
      --border-strong: #94a3b8;
      --ink: #0f172a;
      --muted: #475569;
      --brand: #0f172a;
      --accent: #2563eb;
      --accent-hover: #1d4ed8;
      --accent-soft: rgba(37, 99, 235, 0.18);
      --ok-bg: #d1fae5;
      --ok-ink: #065f46;
      --warn-bg: #fef3c7;
      --warn-ink: #92400e;
      --err-bg: #fee2e2;
      --err-ink: #991b1b;
      --radius: 12px;
      --shadow: 0 4px 14px rgba(15, 23, 42, 0.08), 0 1px 3px rgba(15, 23, 42, 0.06);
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
      min-height: 60px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 10px 28px;
      background: var(--header-bg);
      color: #f8fafc;
      border-bottom: 3px solid var(--header-border);
      box-shadow: 0 4px 16px rgba(15, 23, 42, 0.24);
    }}
    .brand {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
    }}
    .brand-logo {{
      width: 32px;
      height: 32px;
      border-radius: 8px;
      background: var(--accent);
      color: #ffffff;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-weight: 800;
      font-size: 0.8rem;
      letter-spacing: 0.04em;
      box-shadow: 0 2px 6px rgba(37, 99, 235, 0.4);
    }}
    .brand h1 {{
      margin: 0;
      font-size: 1.02rem;
      font-weight: 700;
      letter-spacing: -0.02em;
      color: #ffffff;
    }}
    .version-tag {{
      font-size: 0.78rem;
      font-weight: 600;
      color: #94a3b8;
    }}
    .badge {{
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 600;
      background: var(--surface-subtle);
      color: var(--ink);
      border: 1px solid var(--border);
      font-variant-numeric: tabular-nums;
    }}
    .header-chip {{
      padding: 4px 10px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 600;
      background: #1e293b;
      color: #cbd5e1;
      border: 1px solid #334155;
      font-variant-numeric: tabular-nums;
    }}
    .status-pill {{
      padding: 3px 10px;
      border-radius: 999px;
      font-size: 0.74rem;
      font-weight: 700;
    }}
    .status-ok {{ background: #10b981; color: #022c22; }}
    .status-warn {{ background: #f59e0b; color: #451a03; }}
    .view-nav {{
      display: inline-flex;
      gap: 4px;
      padding: 4px;
      border-radius: 10px;
      background: #1e293b;
      border: 1px solid #334155;
      flex-wrap: wrap;
    }}
    .view-nav-btn {{
      padding: 6px 14px;
      border-radius: 7px;
      border: none;
      background: transparent;
      color: #cbd5e1;
      font-size: 0.83rem;
      font-weight: 600;
      cursor: pointer;
      transition: background 0.15s ease, color 0.15s ease;
    }}
    .view-nav-btn:hover {{
      color: #ffffff;
      background: #273549;
    }}
    .view-nav-btn.active {{
      background: var(--accent);
      color: #ffffff;
      box-shadow: 0 1px 4px rgba(37, 99, 235, 0.45);
    }}
    .nav-actions {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }}
    a.btn-link {{
      color: #cbd5e1;
      text-decoration: none;
      font-size: 0.8rem;
      font-weight: 600;
      padding: 5px 10px;
      border-radius: 8px;
      border: 1px solid #334155;
      background: #1e293b;
      transition: color 0.15s ease, background 0.15s ease, border-color 0.15s ease;
    }}
    a.btn-link:hover {{
      color: #ffffff;
      background: #334155;
      border-color: #475569;
    }}
    main.dashboard {{
      max-width: 1380px;
      margin: 22px auto 36px;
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
      gap: 14px;
    }}
    .kpi-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-top: 3px solid var(--accent);
      border-radius: var(--radius);
      padding: 16px 18px;
      box-shadow: var(--shadow);
    }}
    .kpi-label {{
      font-size: 0.72rem;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
      font-weight: 700;
    }}
    .kpi-value {{
      margin-top: 4px;
      font-size: 1.5rem;
      font-weight: 800;
      color: var(--ink);
      font-variant-numeric: tabular-nums;
      letter-spacing: -0.02em;
    }}
    .kpi-sub {{
      margin-top: 2px;
      font-size: 0.78rem;
      color: var(--muted);
      font-variant-numeric: tabular-nums;
    }}
    .workspace-grid {{
      display: grid;
      grid-template-columns: minmax(0, 1.55fr) minmax(350px, 0.95fr);
      gap: 20px;
      align-items: start;
    }}
    .modules-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 20px;
      align-items: start;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
      overflow: hidden;
    }}
    .card-header {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 14px 20px;
      background: var(--surface-header);
      border-bottom: 1px solid var(--border);
    }}
    .card-header h2, .card-header h3 {{
      margin: 0;
      font-size: 0.98rem;
      font-weight: 700;
      letter-spacing: -0.015em;
      color: var(--ink);
    }}
    .card-body {{
      padding: 18px 20px 20px;
    }}
    .summary-pill {{
      padding: 4px 11px;
      border-radius: 999px;
      font-size: 0.75rem;
      font-weight: 700;
      background: #dbeafe;
      color: #1e40af;
      border: 1px solid #bfdbfe;
      font-variant-numeric: tabular-nums;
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
      padding: 6px 14px;
      border-radius: 6px;
      border: none;
      background: transparent;
      color: var(--muted);
      cursor: pointer;
      font-weight: 600;
      font-size: 0.83rem;
      transition: background 0.15s ease, color 0.15s ease;
    }}
    .tab-btn:hover {{
      color: var(--ink);
    }}
    .tab-btn.active {{
      background: var(--header-bg);
      color: #ffffff;
      box-shadow: 0 1px 3px rgba(15, 23, 42, 0.2);
    }}
    .inline-select {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 0.8rem;
      font-weight: 700;
      color: var(--ink);
    }}
    .controls-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
      margin-bottom: 14px;
    }}
    .upload-action-row {{
      display: flex;
      gap: 12px;
      align-items: stretch;
      margin-bottom: 14px;
    }}
    label {{
      font-size: 0.78rem;
      font-weight: 700;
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
      font-size: 0.85rem;
      font-weight: 500;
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
      border: 1px solid #fca5a5;
      background: var(--err-bg);
      color: var(--err-ink);
      font-weight: 700;
      font-size: 0.86rem;
      margin-bottom: 12px;
    }}
    .status-bar {{
      padding: 10px 12px;
      border-radius: 8px;
      background: var(--surface-header);
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--ink);
    }}
    button.primary, button.secondary, button.danger {{
      padding: 9px 16px;
      border-radius: 8px;
      font-weight: 700;
      font-size: 0.84rem;
      cursor: pointer;
      transition: background 0.15s ease, border-color 0.15s ease, transform 0.08s ease;
    }}
    button.primary {{
      border: 1px solid var(--accent-hover);
      background: var(--accent);
      color: #ffffff;
      box-shadow: 0 2px 6px rgba(37, 99, 235, 0.25);
    }}
    button.primary:hover {{ background: var(--accent-hover); }}
    button.secondary {{
      border: 1px solid var(--border-strong);
      background: var(--surface);
      color: var(--ink);
    }}
    button.secondary:hover {{ background: var(--surface-header); }}
    button.danger {{
      border: 1px solid #fca5a5;
      background: var(--err-bg);
      color: var(--err-ink);
    }}
    button.danger:hover {{ background: #fecaca; }}
    .drop-zone {{
      flex: 1;
      border: 2px dashed #64748b;
      border-radius: 10px;
      padding: 14px 16px;
      cursor: pointer;
      background: var(--surface-hover);
      transition: border-color 0.15s ease, background 0.15s ease;
      display: flex;
      align-items: center;
      gap: 12px;
      text-align: left;
    }}
    .drop-icon {{
      width: 38px;
      height: 38px;
      flex-shrink: 0;
      border-radius: 9px;
      background: #dbeafe;
      color: var(--accent);
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }}
    .drop-copy {{
      display: flex;
      flex-direction: column;
      gap: 2px;
      min-width: 0;
    }}
    .drop-zone p {{
      margin: 0;
      font-size: 0.86rem;
      font-weight: 700;
      color: var(--ink);
    }}
    .drop-zone small {{
      color: var(--muted);
      font-size: 0.76rem;
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }}
    .drop-zone.dragover, .drop-zone:hover {{
      border-color: var(--accent);
      background: #eff6ff;
    }}
    .scan-cta {{
      min-width: 175px;
      display: inline-flex;
      align-items: center;
      justify-content: center;
    }}
    .canvas-frame {{
      position: relative;
      background: var(--stage-bg);
      border: 1px solid #1e293b;
      border-radius: 10px;
      padding: 10px;
      min-height: 380px;
      display: flex;
      align-items: center;
      justify-content: center;
    }}
    .canvas-placeholder {{
      position: absolute;
      inset: 0;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 6px;
      color: #94a3b8;
      font-size: 0.86rem;
      font-weight: 600;
      pointer-events: none;
      text-align: center;
      padding: 16px;
    }}
    .canvas-placeholder.hidden {{ display: none; }}
    canvas {{
      width: 100%;
      max-height: 480px;
      object-fit: contain;
      display: block;
      border-radius: 6px;
    }}
    video {{
      width: 100%;
      max-height: 280px;
      border-radius: 10px;
      border: 1px solid var(--border);
      background: #0f172a;
    }}
    .hidden {{ display: none; }}
    .plate-card {{
      border: 1px solid var(--border);
      border-left: 4px solid var(--accent);
      background: var(--surface-hover);
      border-radius: 10px;
      padding: 14px 16px;
      margin-bottom: 12px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
    }}
    .plate-card-live {{
      border-color: #10b981;
      border-left: 4px solid #10b981;
      background: #f0fdf4;
    }}
    .detected-badge {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.68rem;
      font-weight: 800;
      background: var(--ok-bg);
      color: var(--ok-ink);
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }}
    .tracking-badge {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.68rem;
      font-weight: 800;
      background: #dbeafe;
      color: #1e40af;
      text-transform: uppercase;
      letter-spacing: 0.03em;
      margin-left: 4px;
    }}
    .video-playback-bar {{
      display: flex;
      align-items: center;
      gap: 12px;
      padding: 10px 14px;
      border-radius: 10px;
      background: #0f172a;
      color: #e2e8f0;
      border: 1px solid #334155;
      margin-bottom: 12px;
    }}
    .video-playback-bar input[type="range"] {{
      flex: 1;
      accent-color: var(--accent);
      cursor: pointer;
    }}
    .video-time-readout {{
      font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
      font-size: 0.78rem;
      font-weight: 700;
      color: #cbd5e1;
      font-variant-numeric: tabular-nums;
      white-space: nowrap;
    }}
    .video-batch-row {{
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
      padding-top: 8px;
      border-top: 1px solid var(--border);
      margin-bottom: 10px;
    }}
    .plate-empty {{
      border: 1px dashed var(--border-strong);
      background: var(--surface-hover);
      border-radius: 10px;
      padding: 18px 16px;
      display: flex;
      flex-direction: column;
      align-items: flex-start;
      gap: 8px;
    }}
    .plate-visual {{
      display: inline-flex;
      align-items: stretch;
      border: 2px solid #0f172a;
      border-radius: 6px;
      overflow: hidden;
      background: #ffffff;
      box-shadow: 0 2px 5px rgba(15, 23, 42, 0.14);
      margin-bottom: 7px;
    }}
    .plate-visual-muted {{
      opacity: 0.55;
      margin-bottom: 2px;
    }}
    .plate-eu-band {{
      width: 26px;
      background: #1d4ed8;
      color: #ffffff;
      font-size: 0.66rem;
      font-weight: 800;
      display: flex;
      align-items: flex-end;
      justify-content: center;
      padding-bottom: 5px;
      letter-spacing: 0.02em;
    }}
    .plate-number {{
      padding: 5px 14px;
      font-family: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
      font-size: 1.35rem;
      font-weight: 800;
      letter-spacing: 0.09em;
      color: #0f172a;
      font-variant-numeric: tabular-nums;
    }}
    .valid-pill {{
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 0.69rem;
      font-weight: 700;
      margin-left: 6px;
      text-transform: uppercase;
    }}
    .valid-ok {{ background: var(--ok-bg); color: var(--ok-ink); }}
    .valid-warn {{ background: var(--warn-bg); color: var(--warn-ink); }}
    .conf-track {{
      width: 90px;
      height: 6px;
      border-radius: 999px;
      background: #cbd5e1;
      margin-top: 7px;
      overflow: hidden;
    }}
    .conf-fill {{
      height: 100%;
      background: var(--accent);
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
      margin-top: 14px;
      border: 1px solid var(--border);
      border-radius: 10px;
      background: var(--surface-header);
      padding: 9px 14px;
    }}
    details.tools-drawer summary, details.json-drawer summary {{
      cursor: pointer;
      font-size: 0.82rem;
      font-weight: 700;
      color: var(--ink);
    }}
    details.tools-drawer .controls-row {{ margin-top: 12px; margin-bottom: 4px; }}
    pre {{
      background: #0f172a;
      color: #e2e8f0;
      border: 1px solid #334155;
      border-radius: 8px;
      padding: 12px;
      overflow-x: auto;
      max-height: 240px;
      font-size: 0.78rem;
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
      .workspace-grid {{ grid-template-columns: 1fr; }}
    }}
    @media (max-width: 900px) {{
      .modules-grid {{ grid-template-columns: 1fr; }}
    }}
    @media (max-width: 600px) {{
      header {{ padding: 12px 16px; }}
      main.dashboard {{ padding: 0 14px; margin: 16px auto 28px; }}
      .kpi-grid {{ grid-template-columns: 1fr; }}
      .card-header, .card-body {{ padding: 14px 16px; }}
      .upload-action-row {{ flex-direction: column; }}
      .scan-cta {{ width: 100%; min-height: 42px; }}
      .controls-row {{ flex-direction: column; align-items: stretch; }}
      .controls-row label, select, input[type="text"], input[type="number"],
      button.primary, button.secondary, button.danger {{
        width: 100%;
        min-height: 40px;
      }}
      .canvas-frame {{ min-height: 240px; }}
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
        History &amp; Tools
      </button>
    </nav>
    <div class="nav-actions">
      <span id="runtimeInfoBadge" class="header-chip">Backend: ...</span>
      <a class="btn-link" href="/docs" target="_blank" rel="noopener">API Docs</a>
      <a class="btn-link" href="/metrics" target="_blank" rel="noopener">Metrics</a>
    </div>
  </header>

  <main class="dashboard">
    <div id="scannerView" class="view-panel">
      <section class="workspace-grid">
        <div class="card">
          <div class="card-header">
            <div class="tabs">
              <button type="button" class="tab-btn active" data-tab="imageTab">Image Scan</button>
              <button type="button" class="tab-btn" data-tab="videoTab">Video Scan</button>
              <button type="button" class="tab-btn" data-tab="cameraTab">Webcam</button>
            </div>
            <label class="inline-select">
              Country
              <select id="countryCode">
                {options_html}
              </select>
            </label>
          </div>

          <div class="card-body">
            <div id="imageTab" class="tab-panel">
              <div class="upload-action-row">
                <div id="dropZone" class="drop-zone">
                  <span class="drop-icon" aria-hidden="true">
                    <svg width="20" height="20" viewBox="0 0 24 24" fill="none"
                      stroke="currentColor" stroke-width="2" stroke-linecap="round"
                      stroke-linejoin="round">
                      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                      <polyline points="17 8 12 3 7 8" />
                      <line x1="12" y1="3" x2="12" y2="15" />
                    </svg>
                  </span>
                  <div class="drop-copy">
                    <p>Select or drop vehicle image</p>
                    <small id="dropZoneSub">Supports PNG, JPG, and WEBP</small>
                  </div>
                  <input
                    id="imageInput"
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    class="hidden"
                  >
                </div>
                <button id="scanImageBtn" type="button" class="primary scan-cta">
                  Scan Selected Image
                </button>
              </div>
            </div>

            <div id="videoTab" class="tab-panel hidden">
              <div class="controls-row">
                <label style="flex: 1; min-width: 220px;">
                  Video File (.mp4, .avi, .mov, .webm)
                  <input id="videoInput" type="file" accept="video/*">
                </label>
                <label>
                  Tracking Engine
                  <select id="videoSpeedSelect">
                    <option value="fast:10" selected>Smooth 30 FPS (Recommended)</option>
                    <option value="fast:15">Ultra Tracking 30 FPS (15 Hz)</option>
                    <option value="hq:6">High-Res Accurate (s-608)</option>
                  </select>
                </label>
              </div>
              <div class="controls-row">
                <button id="playTrackVideoBtn" type="button" class="primary">
                  Play &amp; Track Live
                </button>
                <button id="pauseVideoBtn" type="button" class="secondary">Pause</button>
                <button id="restartVideoBtn" type="button" class="secondary">Restart</button>
              </div>
              <div id="videoProgressRow" class="video-playback-bar">
                <input id="videoSeekBar" type="range" min="0" max="1000" value="0">
                <span id="videoTimeLabel" class="video-time-readout">00:00 / 00:00</span>
              </div>
              <div class="video-batch-row">
                <label class="inline-select">
                  Batch Frames
                  <input id="maxVideoFrames" type="number" min="1" max="16" value="8">
                </label>
                <button id="scanVideoBtn" type="button" class="secondary">Batch Analyze</button>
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
              <div id="canvasPlaceholder" class="canvas-placeholder">
                <span>Optical Preview Stage</span>
                <small>Vehicle image or camera frame will appear here with detections</small>
              </div>
              <canvas id="previewCanvas" width="640" height="360"></canvas>
            </div>

            <details class="tools-drawer">
              <summary>Image Tools: Quality, Annotation &amp; Redaction</summary>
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
              <div id="qualityBanner" class="meta"></div>
            </details>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h2>Scan Results</h2>
            <span id="scanSummaryPill" class="summary-pill">Ready</span>
          </div>
          <div class="card-body">
            <div id="wlAlertBanner" class="alert-banner hidden"></div>
            <div id="statusMsg" class="status-bar">
              Select an image, video, or camera frame to scan.
            </div>
            <div id="platesContainer" style="margin-top: 14px;">
              <div class="plate-empty">
                <div class="plate-visual plate-visual-muted">
                  <span class="plate-eu-band">TR</span>
                  <span class="plate-number">-- --- --</span>
                </div>
                <div class="meta">Detected license plates will appear here after scanning.</div>
              </div>
            </div>
            <details class="json-drawer">
              <summary>Raw JSON Response</summary>
              <pre id="rawJson">{{}}</pre>
            </details>
          </div>
        </div>
      </section>
    </div>

    <div id="operationsView" class="view-panel hidden">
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
          <div class="card-body">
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
        </div>

        <div class="card">
          <div class="card-header">
            <h3>Watchlist Management</h3>
            <button id="refreshWlBtn" type="button" class="secondary">Refresh</button>
          </div>
          <div class="card-body">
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
        </div>

        <div class="card">
          <div class="card-header">
            <h3>Active Learning Queue</h3>
            <div class="controls-row" style="margin: 0;">
              <button id="refreshAlBtn" type="button" class="secondary">Refresh</button>
              <button id="clearAlBtn" type="button" class="danger">Clear Queue</button>
            </div>
          </div>
          <div class="card-body">
            <div id="alQueueSummary" class="meta" style="margin-bottom: 10px;">Queued: 0</div>
            <div id="alQueueList" class="meta scroll-list">No hard examples queued.</div>
          </div>
        </div>

        <div class="card">
          <div class="card-header">
            <h3>Plate Format Validator &amp; Telemetry</h3>
          </div>
          <div class="card-body">
            <div class="controls-row">
              <input id="validatorPlateInput" type="text" placeholder="34 A8C 123">
              <button id="validatePlateBtn" type="button" class="secondary">Validate</button>
              <button id="detectCountryBtn" type="button" class="primary">
                Auto-Detect Country
              </button>
            </div>
            <div id="validatorResult" class="meta" style="margin-bottom: 8px;"></div>
            <div class="telemetry-strip">
              <span id="runtimeMetricsStrip" class="meta">Requests: 0 | Cache: disabled</span>
              <button id="clearCacheBtn" type="button" class="secondary">Clear Cache</button>
            </div>
          </div>
        </div>
      </section>
    </div>
  </main>

  <script>
    const readyPill = document.getElementById("readyPill");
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

    let selectedImageFile = null;
    let lastRedactedDataUrl = null;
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
        if (btn.dataset.tab !== "videoTab") {{
          stopLiveVideoPlayback();
        }}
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
      canvasPlaceholder.classList.add("hidden");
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
        ctx.fillStyle = "rgba(15, 23, 42, 0.92)";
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
      scanSummaryPill.textContent = `${{plates.length}} plate(s) | ${{ms}} ms`;
      statusMsg.textContent = `Detected ${{plates.length}} plate(s) in ${{ms}} ms.`;
      if (plates.length === 0) {{
        platesContainer.innerHTML = '<div class="meta">No plates detected above threshold.</div>';
        return;
      }}
      platesContainer.innerHTML = plates.map((p) => {{
        const pct = Math.round(p.combined_confidence * 100);
        const code = p.country_code || "TR";
        const validClass = p.is_valid_format ? "valid-ok" : "valid-warn";
        const validLabel = p.is_valid_format ? "VALID" : "REVIEW";
        return `
        <div class="plate-card">
          <div>
            <div class="plate-visual">
              <span class="plate-eu-band">${{code}}</span>
              <span class="plate-number">${{p.plate_text}}</span>
            </div>
            <div class="meta">
              Raw: ${{p.raw_text}}
              <span class="valid-pill ${{validClass}}">${{validLabel}}</span>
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
      scanSummaryPill.textContent = `${{tracks.length}} track(s)`;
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
      dropZoneSub.textContent = `Selected: ${{file.name}}`;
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
      canvasPlaceholder.classList.add("hidden");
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

    function formatVideoTime(sec) {{
      if (!Number.isFinite(sec) || sec < 0) return "00:00";
      const total = Math.floor(sec);
      const mins = String(Math.floor(total / 60)).padStart(2, "0");
      const secs = String(total % 60).padStart(2, "0");
      return `${{mins}}:${{secs}}`;
    }}

    function updateVideoSeekReadout() {{
      const cur = hiddenVideo.currentTime || 0;
      const dur = Number.isFinite(hiddenVideo.duration) ? hiddenVideo.duration : 0;
      videoTimeLabel.textContent = `${{formatVideoTime(cur)}} / ${{formatVideoTime(dur)}}`;
      if (dur > 0) {{
        videoSeekBar.value = String(Math.round((cur / dur) * 1000));
      }}
    }}

    function boxIoU(a, b) {{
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
    }}

    function isNearPlateText(a, b) {{
      if (!a || !b) return false;
      if (a === b) return true;
      if (a.length !== b.length || a.length < 5) return false;
      let diffs = 0;
      for (let i = 0; i < a.length; i++) {{
        if (a[i] !== b[i]) diffs += 1;
        if (diffs > 1) return false;
      }}
      return diffs <= 1;
    }}

    function seekHiddenVideo(targetTime) {{
      if (Math.abs((hiddenVideo.currentTime || 0) - targetTime) < 0.004) {{
        return Promise.resolve();
      }}
      return new Promise((resolve) => {{
        let settled = false;
        const finish = () => {{
          if (settled) return;
          settled = true;
          clearTimeout(timer);
          resolve();
        }};
        const timer = setTimeout(finish, 600);
        hiddenVideo.addEventListener("seeked", finish, {{ once: true }});
        hiddenVideo.currentTime = targetTime;
      }});
    }}

    function canvasToJpegBlob(canvas, quality) {{
      return new Promise((resolve) => {{
        canvas.toBlob((blob) => resolve(blob), "image/jpeg", quality);
      }});
    }}

    function drawFrameSyncedOverlays(overlays, vw, vh) {{
      const baseWidth = Math.max(3, Math.round(vw / 240));
      const fontSize = Math.max(15, Math.round(vw / 34));
      ctx.font = `bold ${{fontSize}}px sans-serif`;
      for (const item of overlays) {{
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
        const label = `${{item.text}} (${{pct}}%)`;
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
      }}
    }}

    function renderLiveVideoDetections(currentVideoTime) {{
      const dedupByPlate = new Map();
      for (const t of liveVideoTracks) {{
        if (!t.confirmed) continue;
        const existing = dedupByPlate.get(t.consensusText);
        if (
          !existing
          || t.totalVotes > existing.totalVotes
          || (t.totalVotes === existing.totalVotes && t.lastVideoTime > existing.lastVideoTime)
        ) {{
          dedupByPlate.set(t.consensusText, t);
        }}
      }}
      const confirmedList = Array.from(dedupByPlate.values());
      const activeCount = confirmedList.filter(
        (t) => Math.abs(currentVideoTime - t.lastVideoTime) <= 0.6
      ).length;
      scanSummaryPill.textContent = `${{confirmedList.length}} detected | ${{activeCount}} active`;
      if (confirmedList.length === 0) {{
        platesContainer.innerHTML =
          '<div class="meta">Scanning video frames for confirmed plates...</div>';
        return;
      }}
      const ordered = confirmedList
        .slice()
        .sort((a, b) => b.lastVideoTime - a.lastVideoTime);
      platesContainer.innerHTML = ordered
        .map((t) => {{
          const pct = Math.round(t.consensusConf * 100);
          const isActive = Math.abs(currentVideoTime - t.lastVideoTime) <= 0.6;
          const cardCls = isActive ? "plate-card plate-card-live" : "plate-card";
          const validCls = t.isValidFormat ? "valid-ok" : "valid-warn";
          const validTxt = t.isValidFormat ? "VALID" : "REVIEW";
          const liveBadge = isActive ? '<span class="tracking-badge">TRACKING</span>' : "";
          const timeStamp = formatVideoTime(t.lastVideoTime);
          return `
          <div class="${{cardCls}}">
            <div>
              <div style="margin-bottom:6px;">
                <span class="detected-badge">DETECTED</span>
                ${{liveBadge}}
                <span class="meta" style="margin-left:6px;">@ ${{timeStamp}}</span>
              </div>
              <div class="plate-visual">
                <span class="plate-eu-band">${{t.countryCode}}</span>
                <span class="plate-number">${{t.consensusText}}</span>
              </div>
              <div class="meta">
                ${{t.totalVotes}} frames
                <span class="valid-pill ${{validCls}}">${{validTxt}}</span>
              </div>
            </div>
            <div style="text-align:right;">
              <span class="badge">${{pct}}%</span>
              <div class="conf-track"><div class="conf-fill" style="width:${{pct}}%"></div></div>
            </div>
          </div>
        `;
        }})
        .join("");
    }}

    function matchAndUpdateLiveTracks(plates, scaleX, scaleY, currentVideoTime) {{
      const usedTrackIds = new Set();
      const frameOverlays = [];
      const selectedCountry = (countrySelect.value || "").trim();
      for (const p of plates) {{
        const sb = {{
          x_min: p.bbox.x_min * scaleX,
          y_min: p.bbox.y_min * scaleY,
          x_max: p.bbox.x_max * scaleX,
          y_max: p.bbox.y_max * scaleY,
        }};
        const area = Math.max(1, (sb.x_max - sb.x_min) * (sb.y_max - sb.y_min));
        const cx = (sb.x_min + sb.x_max) * 0.5;
        const cy = (sb.y_min + sb.y_max) * 0.5;
        const diagDet = Math.hypot(sb.x_max - sb.x_min, sb.y_max - sb.y_min);

        let bestTrack = null;
        let bestScore = 0;
        for (const t of liveVideoTracks) {{
          if (usedTrackIds.has(t.id)) continue;
          const timeDelta = Math.abs(currentVideoTime - t.lastVideoTime);
          if (timeDelta > 8.0) continue;
          const dtSec = Math.max(0.01, currentVideoTime - t.lastVideoTime);
          const predBox = {{
            x_min: t.bbox.x_min + t.vx * dtSec,
            y_min: t.bbox.y_min + t.vy * dtSec,
            x_max: t.bbox.x_max + t.vx * dtSec,
            y_max: t.bbox.y_max + t.vy * dtSec,
          }};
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
          if (isNearPlateText(t.consensusText, p.plate_text)) {{
            score = iou >= 0.15 ? 1.5 + iou : 1.25;
          }} else if (timeDelta <= 1.5) {{
            if (iou >= 0.15) {{
              score = 1.0 + iou;
            }} else if (distRatio <= 2.5 && areaRatio <= 4.5) {{
              score = Math.max(0.05, 0.9 - distRatio / 3.2);
            }}
          }}
          if (score > bestScore) {{
            bestScore = score;
            bestTrack = t;
          }}
        }}

        if (bestTrack === null) {{
          bestTrack = {{
            id: liveTrackNextId++,
            bbox: sb,
            vx: 0,
            vy: 0,
            votesByText: {{}},
            totalVotes: 0,
            consensusText: p.plate_text,
            consensusConf: p.combined_confidence,
            isValidFormat: Boolean(p.is_valid_format),
            countryCode: p.country_code || "TR",
            confirmed: false,
            lastVideoTime: currentVideoTime,
          }};
          liveVideoTracks.push(bestTrack);
        }} else {{
          const dtSec = Math.max(0.03, Math.abs(currentVideoTime - bestTrack.lastVideoTime));
          const prevCx = (bestTrack.bbox.x_min + bestTrack.bbox.x_max) * 0.5;
          const prevCy = (bestTrack.bbox.y_min + bestTrack.bbox.y_max) * 0.5;
          const instVx = (cx - prevCx) / dtSec;
          const instVy = (cy - prevCy) / dtSec;
          bestTrack.vx = 0.6 * instVx + 0.4 * bestTrack.vx;
          bestTrack.vy = 0.6 * instVy + 0.4 * bestTrack.vy;
          bestTrack.bbox = sb;
          bestTrack.lastVideoTime = currentVideoTime;
        }}
        usedTrackIds.add(bestTrack.id);

        const areaWeight = Math.min(4.0, Math.max(0.5, Math.sqrt(area) / 40.0));
        const validBonus = p.is_valid_format ? 2.2 : 1.0;
        const voteWeight = Math.max(1e-4, p.combined_confidence) * validBonus * areaWeight;
        const existing = bestTrack.votesByText[p.plate_text] || {{
          score: 0,
          confSum: 0,
          count: 0,
          isValid: Boolean(p.is_valid_format),
          country: p.country_code || "TR",
        }};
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
        for (const [txt, entry] of Object.entries(bestTrack.votesByText)) {{
          if (entry.score > bestVoteScore) {{
            bestVoteScore = entry.score;
            winnerText = txt;
            winnerEntry = entry;
          }}
        }}
        bestTrack.consensusText = winnerText;
        bestTrack.consensusConf = Math.min(
          1,
          Math.max(0, winnerEntry.confSum / Math.max(1, winnerEntry.count))
        );
        bestTrack.isValidFormat = winnerEntry.isValid;
        bestTrack.countryCode = winnerEntry.country;
        if (bestTrack.consensusText.length >= 5) {{
          if (selectedCountry !== "") {{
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
            ) {{
              bestTrack.confirmed = true;
            }}
          }} else if (
            (bestTrack.isValidFormat && bestTrack.consensusConf >= 0.55)
            || (
              bestTrack.consensusText.length >= 6
              && bestTrack.totalVotes >= 2
              && bestTrack.consensusConf >= 0.78
            )
          ) {{
            bestTrack.confirmed = true;
          }}
        }}

        if (bestTrack.isValidFormat || bestTrack.consensusText.length >= 5) {{
          frameOverlays.push({{
            trackId: bestTrack.id,
            bbox: sb,
            text: bestTrack.consensusText,
            confidence: bestTrack.consensusConf,
            isValid: bestTrack.isValidFormat,
          }});
        }}
      }}

      const newlyConfirmed = liveVideoTracks.filter(
        (t) => t.confirmed && !liveWatchlistCheckedPlates.has(t.consensusText)
      );
      if (newlyConfirmed.length > 0) {{
        newlyConfirmed.forEach((t) => liveWatchlistCheckedPlates.add(t.consensusText));
        checkWatchlistMatches(
          newlyConfirmed.map((t) => ({{
            plate_text: t.consensusText,
            country_code: t.countryCode,
          }}))
        );
      }}
      return frameOverlays;
    }}

    function drawCurrentVideoFrameWithOverlay() {{
      const vw = hiddenVideo.videoWidth;
      const vh = hiddenVideo.videoHeight;
      if (!vw || !vh) return;
      canvasPlaceholder.classList.add("hidden");
      if (previewCanvas.width !== vw || previewCanvas.height !== vh) {{
        previewCanvas.width = vw;
        previewCanvas.height = vh;
      }}
      ctx.drawImage(hiddenVideo, 0, 0, vw, vh);
      updateVideoSeekReadout();
    }}

    function parseVideoEngineConfig() {{
      const parts = (videoSpeedSelect.value || "fast:10").split(":");
      const fastMode = parts[0] !== "hq";
      const detectHz = Math.max(2, parseInt(parts[1] || "10", 10) || 10);
      return {{
        fastMode,
        detectHz,
        detectGapSec: 1.0 / detectHz,
        minFrameGapSec: 0.028,
        bufferDelaySec: fastMode ? 0.18 : 0.36,
        maxDisplayWidth: 1280,
        maxCaptureWidth: fastMode ? 640 : 1024,
        jpegQuality: fastMode ? 0.72 : 0.84,
      }};
    }}

    function interpolateOverlays(prevOverlays, nextOverlays, alpha) {{
      const t = Math.min(1, Math.max(0, alpha));
      const prevList = prevOverlays || [];
      const nextList = nextOverlays || [];
      if (nextList.length === 0) {{
        return t < 0.55 ? prevList : [];
      }}
      if (prevList.length === 0) {{
        return t > 0.35 ? nextList : [];
      }}
      const nextById = new Map(nextList.map((item) => [item.trackId, item]));
      const out = [];
      const seenNext = new Set();
      for (const a of prevList) {{
        const b = nextById.get(a.trackId);
        if (b) {{
          seenNext.add(b.trackId);
          out.push({{
            trackId: b.trackId,
            bbox: {{
              x_min: a.bbox.x_min + (b.bbox.x_min - a.bbox.x_min) * t,
              y_min: a.bbox.y_min + (b.bbox.y_min - a.bbox.y_min) * t,
              x_max: a.bbox.x_max + (b.bbox.x_max - a.bbox.x_max) * t,
              y_max: a.bbox.y_max + (b.bbox.y_max - a.bbox.y_max) * t,
            }},
            text: b.text,
            confidence: b.confidence,
            isValid: b.isValid,
          }});
        }} else if (t < 0.55) {{
          out.push(a);
        }}
      }}
      if (t > 0.45) {{
        for (const b of nextList) {{
          if (!seenNext.has(b.trackId)) {{
            out.push(b);
          }}
        }}
      }}
      return out;
    }}

    async function snapshotVideoFrameBitmap(dispW, dispH) {{
      if (typeof createImageBitmap === "function") {{
        try {{
          return await createImageBitmap(hiddenVideo, {{
            resizeWidth: dispW,
            resizeHeight: dispH,
            resizeQuality: "medium",
          }});
        }} catch (_err) {{}}
      }}
      const snap = document.createElement("canvas");
      snap.width = dispW;
      snap.height = dispH;
      snap.getContext("2d").drawImage(hiddenVideo, 0, 0, dispW, dispH);
      return snap;
    }}

    function closeFrameBitmap(bitmap) {{
      if (bitmap && typeof bitmap.close === "function") {{
        bitmap.close();
      }}
    }}

    function pumpVideoInferenceQueue(sessionToken, fastMode) {{
      while (liveVideoPlaying && sessionToken === liveSessionToken && liveInFlightRequests < 3) {{
        const entry = liveFrameQueue.find((item) => item.isKey && !item.started);
        if (!entry) break;
        entry.started = true;
        liveInFlightRequests += 1;
        (async () => {{
          const params = new URLSearchParams({{
            fast_mode: fastMode ? "true" : "false",
            min_confidence: "0.45",
            min_detector_confidence: "0.38",
            min_plate_width: "28",
            min_plate_height: "10",
            min_plate_length: "5",
          }});
          if (countrySelect.value) {{
            params.set("country_code", countrySelect.value);
          }}
          try {{
            const resp = await fetch(`/v1/predict/frame?${{params.toString()}}`, {{
              method: "POST",
              headers: {{ "Content-Type": "image/jpeg" }},
              body: entry.blob,
            }});
            if (!liveVideoPlaying || sessionToken !== liveSessionToken) return;
            if (resp.status === 429) {{
              await new Promise((resolve) => setTimeout(resolve, 200));
              entry.started = false;
              return;
            }}
            if (resp.ok) {{
              const data = await resp.json();
              entry.plates = data.plates || [];
              entry.latencyMs = data.latency_ms || 0;
              rawJson.textContent = JSON.stringify(data, null, 2);
            }}
            entry.done = true;
          }} catch (_err) {{
            entry.done = true;
          }} finally {{
            liveInFlightRequests = Math.max(0, liveInFlightRequests - 1);
            if (liveVideoPlaying && sessionToken === liveSessionToken) {{
              pumpVideoInferenceQueue(sessionToken, fastMode);
            }}
          }}
        }})();
      }}
    }}

    async function captureVideoFrameForQueue(sessionToken, cfg) {{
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
      ) {{
        return;
      }}
      if (liveFrameQueue.length >= 18) {{
        const dropIdx = liveFrameQueue.findIndex(
          (item, idx) => idx > 0 && !item.isKey
        );
        if (dropIdx > 0) {{
          const [dropped] = liveFrameQueue.splice(dropIdx, 1);
          closeFrameBitmap(dropped.bitmap);
        }} else {{
          return;
        }}
      }}
      liveCaptureBusy = true;
      try {{
        const dispW = vw > cfg.maxDisplayWidth ? cfg.maxDisplayWidth : vw;
        const dispH = Math.max(2, Math.round((vh * dispW) / vw));
        const isKey = (
          liveLastDetectTime < 0
          || Math.abs(curTime - liveLastDetectTime) >= cfg.detectGapSec * 0.9
          || hiddenVideo.ended
        );
        if (isKey) {{
          const infW = vw > cfg.maxCaptureWidth ? cfg.maxCaptureWidth : vw;
          const infH = Math.max(2, Math.round((vh * infW) / vw));
          if (liveCaptureCanvas.width !== infW || liveCaptureCanvas.height !== infH) {{
            liveCaptureCanvas.width = infW;
            liveCaptureCanvas.height = infH;
          }}
          liveCaptureCtx.drawImage(hiddenVideo, 0, 0, infW, infH);
          const [bitmap, blob] = await Promise.all([
            snapshotVideoFrameBitmap(dispW, dispH),
            canvasToJpegBlob(liveCaptureCanvas, cfg.jpegQuality),
          ]);
          if (!liveVideoPlaying || sessionToken !== liveSessionToken || !blob) {{
            closeFrameBitmap(bitmap);
            return;
          }}
          liveLastCapturedTime = curTime;
          liveLastDetectTime = curTime;
          liveFrameQueue.push({{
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
          }});
          pumpVideoInferenceQueue(sessionToken, cfg.fastMode);
        }} else {{
          const bitmap = await snapshotVideoFrameBitmap(dispW, dispH);
          if (!liveVideoPlaying || sessionToken !== liveSessionToken) {{
            closeFrameBitmap(bitmap);
            return;
          }}
          liveLastCapturedTime = curTime;
          liveFrameQueue.push({{
            bitmap,
            videoTime: curTime,
            dispW,
            dispH,
            isKey: false,
            done: true,
            overlays: null,
          }});
        }}
      }} finally {{
        liveCaptureBusy = false;
      }}
    }}

    function resolveNextKeyframeState() {{
      const nextKey = liveFrameQueue.find((item) => item.isKey);
      if (!nextKey || !nextKey.done) return null;
      if (nextKey.overlays === null) {{
        nextKey.overlays = matchAndUpdateLiveTracks(
          nextKey.plates,
          nextKey.scaleX,
          nextKey.scaleY,
          nextKey.videoTime
        );
        liveLastDetectMs = nextKey.latencyMs || liveLastDetectMs;
      }}
      return nextKey;
    }}

    async function runSyncedVideoPlayback(sessionToken) {{
      const dur = Number.isFinite(hiddenVideo.duration) ? hiddenVideo.duration : 0;
      if (dur <= 0) {{
        liveVideoPlaying = false;
        statusMsg.textContent = "Video duration unavailable.";
        return;
      }}
      const cfg = parseVideoEngineConfig();
      hiddenVideo.playbackRate = cfg.fastMode ? 1.0 : 0.85;
      try {{
        await hiddenVideo.play();
      }} catch (_err) {{
        liveVideoPlaying = false;
        statusMsg.textContent = "Unable to play selected video in browser.";
        return;
      }}
      liveDisplayedTimes = [];

      if (typeof hiddenVideo.requestVideoFrameCallback === "function") {{
        const onVideoFrame = () => {{
          if (!liveVideoPlaying || sessionToken !== liveSessionToken) return;
          captureVideoFrameForQueue(sessionToken, cfg);
          if (!hiddenVideo.ended) {{
            liveVideoVfcId = hiddenVideo.requestVideoFrameCallback(onVideoFrame);
          }}
        }};
        liveVideoVfcId = hiddenVideo.requestVideoFrameCallback(onVideoFrame);
      }}

      const displayTick = (nowMs) => {{
        if (!liveVideoPlaying || sessionToken !== liveSessionToken) return;
        captureVideoFrameForQueue(sessionToken, cfg);

        const nextKey = resolveNextKeyframeState();
        const targetDisplayTime = Math.max(0, (hiddenVideo.currentTime || 0) - cfg.bufferDelaySec);
        const head = liveFrameQueue[0];
        if (head) {{
          const pendingKeyAhead = liveFrameQueue.find(
            (item) => item.isKey && !item.done && item.videoTime <= targetDisplayTime + 0.05
          );
          const dueByClock = head.videoTime <= targetDisplayTime || hiddenVideo.ended;
          const headReady = (
            head.done
            && (!pendingKeyAhead || liveFrameQueue.length > 14 || hiddenVideo.ended)
          );
          if (dueByClock && headReady) {{
            const item = liveFrameQueue.shift();
            let frameOverlays = [];
            let refreshPanel = false;
            if (item.isKey) {{
              if (item.overlays === null) {{
                item.overlays = matchAndUpdateLiveTracks(
                  item.plates,
                  item.scaleX,
                  item.scaleY,
                  item.videoTime
                );
                liveLastDetectMs = item.latencyMs || liveLastDetectMs;
              }}
              frameOverlays = item.overlays;
              liveLastKeyState = {{
                videoTime: item.videoTime,
                overlays: item.overlays,
              }};
              refreshPanel = true;
            }} else if (liveLastKeyState && nextKey) {{
              const span = Math.max(0.01, nextKey.videoTime - liveLastKeyState.videoTime);
              const alpha = (item.videoTime - liveLastKeyState.videoTime) / span;
              frameOverlays = interpolateOverlays(
                liveLastKeyState.overlays,
                nextKey.overlays,
                alpha
              );
            }} else if (liveLastKeyState) {{
              frameOverlays = liveLastKeyState.overlays;
            }} else if (nextKey) {{
              frameOverlays = nextKey.overlays;
            }}

            canvasPlaceholder.classList.add("hidden");
            if (previewCanvas.width !== item.dispW || previewCanvas.height !== item.dispH) {{
              previewCanvas.width = item.dispW;
              previewCanvas.height = item.dispH;
            }}
            ctx.drawImage(item.bitmap, 0, 0, item.dispW, item.dispH);
            drawFrameSyncedOverlays(frameOverlays, item.dispW, item.dispH);
            closeFrameBitmap(item.bitmap);

            liveDisplayedTimes.push(nowMs);
            while (liveDisplayedTimes.length > 0 && nowMs - liveDisplayedTimes[0] > 1000) {{
              liveDisplayedTimes.shift();
            }}
            const fps = liveDisplayedTimes.length;
            videoTimeLabel.textContent =
              `${{formatVideoTime(item.videoTime)}} / ${{formatVideoTime(dur)}}`;
            videoSeekBar.value = String(Math.round((item.videoTime / dur) * 1000));
            if (refreshPanel || Math.abs(item.videoTime - liveLastPanelRenderTime) >= 0.15) {{
              liveLastPanelRenderTime = item.videoTime;
              renderLiveVideoDetections(item.videoTime);
            }}
            statusMsg.textContent =
              `Live ${{fps.toFixed(1)}} FPS | ${{Math.round(liveLastDetectMs)}} ms/detect`
              + ` | ${{formatVideoTime(item.videoTime)}} / ${{formatVideoTime(dur)}}`;
          }}
        }}

        if (
          hiddenVideo.ended
          && liveFrameQueue.length === 0
          && liveInFlightRequests === 0
          && !liveCaptureBusy
        ) {{
          liveVideoPlaying = false;
          renderLiveVideoDetections(dur);
          const count = liveVideoTracks.filter((t) => t.confirmed).length;
          statusMsg.textContent = `Video completed (${{count}} confirmed plate(s)).`;
          loadRuntimeTelemetry();
          return;
        }}
        liveVideoRafId = requestAnimationFrame(displayTick);
      }};

      liveVideoRafId = requestAnimationFrame(displayTick);
    }}

    function stopLiveVideoPlayback() {{
      liveVideoPlaying = false;
      liveSessionToken += 1;
      liveInFlightRequests = 0;
      liveCaptureBusy = false;
      if (liveVideoRafId !== null) {{
        cancelAnimationFrame(liveVideoRafId);
        liveVideoRafId = null;
      }}
      if (
        liveVideoVfcId !== null
        && typeof hiddenVideo.cancelVideoFrameCallback === "function"
      ) {{
        hiddenVideo.cancelVideoFrameCallback(liveVideoVfcId);
        liveVideoVfcId = null;
      }}
      while (liveFrameQueue.length > 0) {{
        const entry = liveFrameQueue.shift();
        closeFrameBitmap(entry.bitmap);
      }}
      if (!hiddenVideo.paused) {{
        hiddenVideo.pause();
      }}
    }}

    videoInput.addEventListener("change", () => {{
      if (!videoInput.files || videoInput.files.length === 0) return;
      stopLiveVideoPlayback();
      if (videoObjectUrl) {{
        URL.revokeObjectURL(videoObjectUrl);
        videoObjectUrl = null;
      }}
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
      hiddenVideo.onloadeddata = () => {{
        drawCurrentVideoFrameWithOverlay();
        statusMsg.textContent = `Loaded video: ${{file.name}}. Click Play & Track Live.`;
        scanSummaryPill.textContent = "Video Ready";
      }};
    }});

    videoSeekBar.addEventListener("input", () => {{
      if (!Number.isFinite(hiddenVideo.duration) || hiddenVideo.duration <= 0) return;
      const targetTime = (parseFloat(videoSeekBar.value) / 1000) * hiddenVideo.duration;
      liveLastCapturedTime = -1;
      liveLastDetectTime = -1;
      liveLastKeyState = null;
      seekHiddenVideo(targetTime).then(() => {{
        if (!liveVideoPlaying) {{
          drawCurrentVideoFrameWithOverlay();
        }}
      }});
    }});

    playTrackVideoBtn.addEventListener("click", () => {{
      if (!videoInput.files || videoInput.files.length === 0) {{
        statusMsg.textContent = "Please select a video file first.";
        return;
      }}
      if (hiddenVideo.ended) {{
        hiddenVideo.currentTime = 0;
        liveLastCapturedTime = -1;
        liveLastDetectTime = -1;
        liveLastKeyState = null;
      }}
      stopLiveVideoPlayback();
      liveVideoPlaying = true;
      const token = liveSessionToken;
      statusMsg.textContent = "Starting 30 FPS live interpolated tracking...";
      runSyncedVideoPlayback(token);
    }});

    pauseVideoBtn.addEventListener("click", () => {{
      stopLiveVideoPlayback();
      drawCurrentVideoFrameWithOverlay();
      statusMsg.textContent = "Video paused.";
    }});

    restartVideoBtn.addEventListener("click", () => {{
      if (!videoInput.files || videoInput.files.length === 0) {{
        statusMsg.textContent = "Please select a video file first.";
        return;
      }}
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
          canvasPlaceholder.classList.add("hidden");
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
        canvasPlaceholder.classList.add("hidden");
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
      canvasPlaceholder.classList.add("hidden");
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
