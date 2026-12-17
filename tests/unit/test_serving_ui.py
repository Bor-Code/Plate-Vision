from fastapi.testclient import TestClient

from plate_vision.serving.app import create_app
from plate_vision.serving.ui import DEFAULT_UI_COUNTRY_CODES, render_scanner_html


def test_render_scanner_html_contains_expected_endpoints_and_countries() -> None:
    html_text = render_scanner_html(
        title="Custom Scanner",
        version="1.2.3",
        country_codes=("DE", "TR", "GB"),
    )
    assert "<!DOCTYPE html>" in html_text
    assert "<title>Custom Scanner</title>" in html_text
    assert "v1.2.3" in html_text
    assert '<option value="TR" selected>TR</option>' in html_text
    assert '<option value="DE">DE</option>' in html_text
    assert "/v1/predict" in html_text
    assert "/v1/predict/video" in html_text
    assert "/v1/audit/recent" in html_text
    assert "/readyz" in html_text


def test_render_scanner_html_escapes_special_characters_and_uses_defaults() -> None:
    html_text = render_scanner_html(
        title="<script>alert(1)</script>",
        version='1.0"&',
        country_codes=(),
    )
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in html_text
    assert "&quot;&amp;" in html_text
    for code in DEFAULT_UI_COUNTRY_CODES:
        assert f">{code}</option>" in html_text


def test_render_scanner_html_selects_first_country_when_tr_absent() -> None:
    html_text = render_scanner_html(country_codes=("de", "fr"))
    assert '<option value="DE" selected>DE</option>' in html_text
    assert '<option value="FR">FR</option>' in html_text


def test_root_ui_endpoint_sets_no_cache_headers_and_serves_light_theme() -> None:
    response = TestClient(create_app()).get("/")
    assert response.status_code == 200
    assert "no-store" in response.headers["cache-control"]
    assert "no-cache" in response.headers["cache-control"]
    assert response.headers["pragma"] == "no-cache"
    assert "--bg: #dfe5ee;" in response.text
    assert "--header-bg: #0f172a;" in response.text
    assert 'class="plate-visual"' in response.text
    assert 'class="view-nav"' in response.text


def test_render_scanner_html_exposes_live_video_tracking_controls() -> None:
    html_text = render_scanner_html()
    for expected in (
        'id="playTrackVideoBtn"',
        'id="pauseVideoBtn"',
        'id="restartVideoBtn"',
        'id="videoSeekBar"',
        'id="videoSpeedSelect"',
        "requestAnimationFrame",
        "renderLiveVideoDetections",
        "runSyncedVideoPlayback",
        "/v1/predict/frame",
        "fast_mode",
        "createImageBitmap",
        "interpolateOverlays",
    ):
        assert expected in html_text


def test_render_scanner_html_exposes_erp_sidebar_hero_kpis_and_parking_controls() -> None:
    html_text = render_scanner_html()
    for expected in (
        'class="erp-sidebar"',
        'class="hero-banner"',
        'class="kpi-card kpi-grad-blue"',
        'id="liveMovementsList"',
        'id="parkingView"',
        'id="operationsView"',
        'id="watchlistView"',
        'id="activeLearningView"',
        'id="toolsView"',
        'id="pluginsView"',
        'id="pluginsList"',
        'id="pluginLogsList"',
        "/v1/plugins",
        "/v1/plugins/logs",
        "data-test-plugin",
        "/test",
        'id="openExecutiveReportBtn"',
        'id="executiveReportModal"',
        'id="loyaltySummaryList"',
        "/v1/plugins/loyalty/summary",
        "/v1/reports/executive",
        'id="operatorHubView"',
        'id="operatorPluginsList"',
        'id="operatorNotesList"',
        'id="opAutoCopyCheck"',
        'id="opSpeechTtsCheck"',
        "/v1/operator/plugins",
        "/v1/operator/notes",
        'html[data-theme="dark"] button.secondary:hover',
        'id="ticketLookupInput"',
        'id="ticketQrPreview"',
        'id="recentTicketsList"',
        "/v1/parking/tickets",
        'id="reservationsList"',
        'id="createReservationBtn"',
        "slot-reserved",
        "/v1/parking/reservations",
        'id="toggleCameraWallBtn"',
        'id="cameraWallGrid"',
        "/v1/cameras/wall",
        'id="myShiftPerfStrip"',
        'id="shiftPerfLeaderboard"',
        "/v1/shifts/performance",
        'id="customRulesList"',
        'id="addCustomRuleBtn"',
        "/v1/plugins/rules",
        'id="runMaintenanceNowBtn"',
        'id="maintenanceHistoryList"',
        "/v1/plugins/maintenance/run",
        "/v1/plugins/maintenance/history",
        'id="valetTicketsList"',
        'id="valetCheckInBtn"',
        "/v1/valet/tickets",
        "/v1/valet/check-in",
        'id="favoritePlatesList"',
        'id="parkingFavoritesStrip"',
        "/v1/operator/favorites",
        'id="incidentsList"',
        'id="incidentPrintModal"',
        "/v1/incidents",
        'id="commandPaletteBtn"',
        'id="commandPaletteModal"',
        'id="shortcutsHelpBtn"',
        'id="shortcutsHelpModal"',
        'id="dashboardOverviewHeader"',
        'id="scannerPageBanner"',
        'data-page-mode="dashboard"',
        'class="page-header-card"',
        'data-nav="audit"',
        'data-nav="watchlist"',
        'data-nav="active-learning"',
        'data-nav="tools"',
        'id="manualBarrierBtn"',
        'id="authLoginOverlay"',
        'id="loginForm"',
        'id="adminOverviewPanel"',
        'id="videoDropZone"',
        'class="studio-player-dock"',
        'class="workspace-grid"',
        'data-role-only="admin"',
        'id="userManagementCard"',
        'id="camerasView"',
        'id="saveTariffBtn"',
        'id="analyticsChartBars"',
        'id="parkingSlotGrid"',
        'id="kioskModeBtn"',
        'id="kioskOverlay"',
        'id="exitKioskBtn"',
        'id="kioskPlateDisplay"',
        "renderParkingSlotGrid",
        "refreshKioskView",
        'id="parkingOccupancyDonut"',
        'id="analyticsSvgChart"',
        "renderOccupancyDonutSvg",
        "renderAnalyticsTrendSvg",
        'id="alReviewedList"',
        'id="toastContainer"',
        'id="corridorView"',
        'id="fleetLezView"',
        'id="batchFilesInput"',
        'id="runBatchScanBtn"',
        "/v1/predict/batch",
        'id="wlBulkInput"',
        'id="wlBulkImportBtn"',
        "/v1/watchlist/bulk",
        'id="modelHealthView"',
        "/v1/shadow/summary",
        "/v1/shadow/records",
        "/v1/monitoring/drift",
        "/v1/predict/video/analytics",
        'id="scanVideoAnalyticsBtn"',
        "/v1/events/stream",
        "/v1/events/recent",
        'id="desktopNotifyBtn"',
        'id="liveStreamStatusPill"',
        'id="langToggleBtn"',
        'id="changeMyPwdBtn"',
        'id="changePasswordModal"',
        'id="adminResetPwdBtn"',
        "/v1/auth/me/password",
        "/v1/auth/users/",
        'id="parkingZonesList"',
        'id="visitorsList"',
        "/v1/parking/zones",
        "/v1/parking/visitors",
        "/manifest.webmanifest",
        'id="globalPlateSearchBtn"',
        'id="vehicleProfileModal"',
        "/v1/vehicles/",
        'id="openShiftBtn"',
        'id="shiftsList"',
        "/v1/shifts/open",
        "/v1/shifts",
        "/scan-frame",
        "/v1/cameras/history",
        'id="cameraHistoryList"',
        'id="anomRulesList"',
        "/v1/alerts/rules",
        "/v1/alerts/evaluate",
        'id="ledBoardLine1"',
        'id="gatePulseBtn"',
        "/v1/gate/hardware/status",
        "/v1/gate/hardware/pulse",
        'id="downloadBackupZipBtn"',
        'id="diagnosticsDetailsList"',
        "/v1/admin/diagnostics",
        'id="dbEngineStatusStrip"',
        "/v1/admin/db/status",
        'id="dbAuditPageInfo"',
        'id="dbAuditPageNextBtn"',
        "/v1/admin/db/query/audit",
        "/v1/admin/backup.zip",
        "/v1/fleet/check-in",
        "/v1/fleet/check-out",
        "/v1/fleet/summary",
        "/v1/lez/inspect",
        "/v1/lez/summary",
        'id="enforcementView"',
        'id="tollView"',
        'id="healthMonitorView"',
        'id="subscriptionsList"',
        'id="receiptModal"',
        "/v1/parking/subscriptions",
        "/v1/webhooks/deliveries",
        "/v1/webhooks/test",
        "/v1/webhooks/replay",
        "/v1/camera/tamper/check",
        "/v1/camera/tamper/alerts",
        "/v1/toll/account",
        "/v1/toll/top-up",
        "/v1/toll/passage",
        "/v1/toll/summary",
        "/v1/enforcement/rule",
        "/v1/enforcement/exempt",
        "/v1/enforcement/evaluate",
        "/v1/enforcement/tickets",
        "/v1/enforcement/summary",
        "/v1/corridor/entry",
        "/v1/corridor/exit",
        "/v1/corridor/summary",
        "/v1/journey/sighting",
        "/v1/journey/query",
        'id="themeToggleBtn"',
        'id="soundToggleBtn"',
        'id="sidebarCollapseBtn"',
        'id="quickSettingsBtn"',
        'id="quickSettingsPopover"',
        'id="highContrastBtn"',
        'data-accent-pick="emerald"',
        "sidebar-collapsed",
        'data-theme="high-contrast"',
        'data-theme="dark"',
        "showToast",
        "playAlertBeep",
        "data-copy-plate",
        "/v1/active-learning/review",
        "/v1/cameras",
        "/v1/parking/tariff",
        "/v1/parking/analytics",
        "/v1/parking/report.csv",
        "/v1/auth/login",
        "/v1/auth/me",
        "/v1/auth/logout",
        "/v1/auth/users",
        'id="authAuditLogsList"',
        'id="refreshAuthAuditBtn"',
        "/v1/auth/audit",
        'id="activeSiteSelect"',
        'id="sitesList"',
        'id="siteSummaryPanel"',
        "/v1/sites",
        'id="enqueueDigestJobBtn"',
        'id="processJobsNowBtn"',
        'id="jobQueueList"',
        "/v1/admin/jobs",
        'id="runDbIntegrityBtn"',
        'id="createDbSnapshotBtn"',
        'id="dbSnapshotsList"',
        "/v1/admin/db/integrity",
        "/v1/admin/db/snapshots",
        "/v1/parking/status",
        "/v1/parking/entry",
        "/v1/parking/exit",
    ):
        assert expected in html_text
    assert "onclick=" not in html_text
