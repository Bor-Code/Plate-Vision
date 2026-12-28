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
    if (window.sessionStorage) {
      const token = window.sessionStorage.getItem("pv_auth_token");
      if (token) {
        headers.Authorization = `Bearer ${token}`;
      }
      const apiKey = window.sessionStorage.getItem("pv_api_key");
      if (apiKey) {
        headers["X-API-Key"] = apiKey;
      }
      const savedSite = window.sessionStorage.getItem("pv_active_site_id");
      if (savedSite) {
        headers["X-Site-ID"] = savedSite;
      }
    }
  } catch (_err) {}
  const siteEl = document.getElementById("activeSiteSelect");
  if (siteEl && siteEl.value) {
    headers["X-Site-ID"] = siteEl.value;
  }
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
const parkingOccupancyDonut = document.getElementById("parkingOccupancyDonut");
const parkingSlotGrid = document.getElementById("parkingSlotGrid");
const kioskModeBtn = document.getElementById("kioskModeBtn");
const kioskOverlay = document.getElementById("kioskOverlay");
const exitKioskBtn = document.getElementById("exitKioskBtn");
const kioskPlateDisplay = document.getElementById("kioskPlateDisplay");
const kioskLedBoard = document.getElementById("kioskLedBoard");
const kioskOccupancyBadge = document.getElementById("kioskOccupancyBadge");
const kioskPulseBtn = document.getElementById("kioskPulseBtn");
const kioskRecentList = document.getElementById("kioskRecentList");
const refreshPluginsBtn = document.getElementById("refreshPluginsBtn");
const pluginsStatusMsg = document.getElementById("pluginsStatusMsg");
const pluginsList = document.getElementById("pluginsList");
const pluginLogsList = document.getElementById("pluginLogsList");
const loyaltySummaryList = document.getElementById("loyaltySummaryList");
const enqueueDigestJobBtn = document.getElementById("enqueueDigestJobBtn");
const processJobsNowBtn = document.getElementById("processJobsNowBtn");
const jobQueueStatsStrip = document.getElementById("jobQueueStatsStrip");
const jobQueueList = document.getElementById("jobQueueList");
const workerStatusBadge = document.getElementById("workerStatusBadge");
const toggleWorkerBtn = document.getElementById("toggleWorkerBtn");
const triggerWorkerCycleBtn = document.getElementById("triggerWorkerCycleBtn");
const openExecutiveReportBtn = document.getElementById("openExecutiveReportBtn");
const executiveReportModal = document.getElementById("executiveReportModal");
const executiveReportBody = document.getElementById("executiveReportBody");
const printExecutiveReportBtn = document.getElementById("printExecutiveReportBtn");
const closeExecutiveReportBtn = document.getElementById("closeExecutiveReportBtn");
const refreshOpPluginsBtn = document.getElementById("refreshOpPluginsBtn");
const opPluginPlateInput = document.getElementById("opPluginPlateInput");
const opPluginMinutesInput = document.getElementById("opPluginMinutesInput");
const operatorPluginsList = document.getElementById("operatorPluginsList");
const operatorPluginResult = document.getElementById("operatorPluginResult");
const opAutoCopyCheck = document.getElementById("opAutoCopyCheck");
const opSpeechTtsCheck = document.getElementById("opSpeechTtsCheck");
const opAutoPrefillGateCheck = document.getElementById("opAutoPrefillGateCheck");
const opAutomationStatus = document.getElementById("opAutomationStatus");
const opQuickCheckPlateInput = document.getElementById("opQuickCheckPlateInput");
const opQuickWatchlistBtn = document.getElementById("opQuickWatchlistBtn");
const opQuickValidateBtn = document.getElementById("opQuickValidateBtn");
const opQuickDetectCountryBtn = document.getElementById("opQuickDetectCountryBtn");
const opQuickCheckResult = document.getElementById("opQuickCheckResult");
const refreshOpNotesBtn = document.getElementById("refreshOpNotesBtn");
const opNotePlateInput = document.getElementById("opNotePlateInput");
const opNotePrioritySelect = document.getElementById("opNotePrioritySelect");
const opNoteContentInput = document.getElementById("opNoteContentInput");
const addOpNoteBtn = document.getElementById("addOpNoteBtn");
const operatorNotesList = document.getElementById("operatorNotesList");
const refreshTicketsBtn = document.getElementById("refreshTicketsBtn");
const ticketLookupInput = document.getElementById("ticketLookupInput");
const ticketLookupBtn = document.getElementById("ticketLookupBtn");
const ticketCheckoutBtn = document.getElementById("ticketCheckoutBtn");
const ticketQrPreview = document.getElementById("ticketQrPreview");
const recentTicketsList = document.getElementById("recentTicketsList");
const receiptQrSlot = document.getElementById("receiptQrSlot");
const refreshReservationsBtn = document.getElementById("refreshReservationsBtn");
const resPlateInput = document.getElementById("resPlateInput");
const resSlotInput = document.getElementById("resSlotInput");
const resZoneInput = document.getElementById("resZoneInput");
const resHoursInput = document.getElementById("resHoursInput");
const createReservationBtn = document.getElementById("createReservationBtn");
const reservationStatusMsg = document.getElementById("reservationStatusMsg");
const reservationsList = document.getElementById("reservationsList");
const toggleCameraWallBtn = document.getElementById("toggleCameraWallBtn");
const cameraWallCard = document.getElementById("cameraWallCard");
const cameraWallGrid = document.getElementById("cameraWallGrid");
const refreshShiftPerfBtn = document.getElementById("refreshShiftPerfBtn");
const myShiftPerfStrip = document.getElementById("myShiftPerfStrip");
const shiftPerfLeaderboard = document.getElementById("shiftPerfLeaderboard");
const customRuleNameInput = document.getElementById("customRuleNameInput");
const customRuleCondSelect = document.getElementById("customRuleCondSelect");
const customRuleValueInput = document.getElementById("customRuleValueInput");
const customRuleActionSelect = document.getElementById("customRuleActionSelect");
const addCustomRuleBtn = document.getElementById("addCustomRuleBtn");
const customRulesList = document.getElementById("customRulesList");
const runMaintenanceNowBtn = document.getElementById("runMaintenanceNowBtn");
const maintenanceHistoryList = document.getElementById("maintenanceHistoryList");
const refreshValetBtn = document.getElementById("refreshValetBtn");
const valetPlateInput = document.getElementById("valetPlateInput");
const valetKeySlotInput = document.getElementById("valetKeySlotInput");
const valetSpotInput = document.getElementById("valetSpotInput");
const valetDriverInput = document.getElementById("valetDriverInput");
const valetCheckInBtn = document.getElementById("valetCheckInBtn");
const valetTicketsList = document.getElementById("valetTicketsList");
const favPlateInput = document.getElementById("favPlateInput");
const favLabelInput = document.getElementById("favLabelInput");
const addFavPlateBtn = document.getElementById("addFavPlateBtn");
const favoritePlatesList = document.getElementById("favoritePlatesList");
const parkingFavoritesStrip = document.getElementById("parkingFavoritesStrip");
const refreshIncidentsBtn = document.getElementById("refreshIncidentsBtn");
const incPlateInput = document.getElementById("incPlateInput");
const incSeveritySelect = document.getElementById("incSeveritySelect");
const incCategoryInput = document.getElementById("incCategoryInput");
const incDescInput = document.getElementById("incDescInput");
const createIncidentBtn = document.getElementById("createIncidentBtn");
const incidentsList = document.getElementById("incidentsList");
const incidentPrintModal = document.getElementById("incidentPrintModal");
const incidentPrintBody = document.getElementById("incidentPrintBody");
const printIncidentBtn = document.getElementById("printIncidentBtn");
const closeIncidentModalBtn = document.getElementById("closeIncidentModalBtn");
const commandPaletteBtn = document.getElementById("commandPaletteBtn");
const commandPaletteModal = document.getElementById("commandPaletteModal");
const commandPaletteInput = document.getElementById("commandPaletteInput");
const commandPaletteList = document.getElementById("commandPaletteList");
const closeCommandPaletteBtn = document.getElementById("closeCommandPaletteBtn");
const shortcutsHelpBtn = document.getElementById("shortcutsHelpBtn");
const shortcutsHelpModal = document.getElementById("shortcutsHelpModal");
const closeShortcutsHelpBtn = document.getElementById("closeShortcutsHelpBtn");
let latestActiveSessionsCache = [];
let latestIncidentsCache = {};
let paletteSelectedIdx = 0;
let paletteFilteredActions = [];
let latestReservedSlotMap = {};
const parkingRevenueTotal = document.getElementById("parkingRevenueTotal");
const parkingActiveList = document.getElementById("parkingActiveList");
const parkingClosedList = document.getElementById("parkingClosedList");
const refreshParkingBtn = document.getElementById("refreshParkingBtn");
const stageCardTitle = document.getElementById("stageCardTitle");
const dashboardOverviewHeader = document.getElementById("dashboardOverviewHeader");
const scannerView = document.getElementById("scannerView");
const scannerPageBanner = document.getElementById("scannerPageBanner");
const scannerPageTitle = document.getElementById("scannerPageTitle");
const scannerPageSubtitle = document.getElementById("scannerPageSubtitle");
const pageCountrySelect = document.getElementById("pageCountrySelect");
const connStatusLabel = document.getElementById("connStatusLabel");
const wlCheckInput = document.getElementById("wlCheckInput");
const wlCheckBtn = document.getElementById("wlCheckBtn");
const wlCheckResult = document.getElementById("wlCheckResult");
const apiKeyInput = document.getElementById("apiKeyInput");
const saveApiKeyBtn = document.getElementById("saveApiKeyBtn");
const authLoginOverlay = document.getElementById("authLoginOverlay");
const appShell = document.getElementById("appShell");
const loginForm = document.getElementById("loginForm");
const loginUsername = document.getElementById("loginUsername");
const loginPassword = document.getElementById("loginPassword");
const loginErrorBanner = document.getElementById("loginErrorBanner");
const fillAdminDemoBtn = document.getElementById("fillAdminDemoBtn");
const fillOperatorDemoBtn = document.getElementById("fillOperatorDemoBtn");
const logoutBtn = document.getElementById("logoutBtn");
const userRoleBadge = document.getElementById("userRoleBadge");
const operatorAvatar = document.getElementById("operatorAvatar");
const operatorNameLabel = document.getElementById("operatorNameLabel");
const adminBackendVal = document.getElementById("adminBackendVal");
const adminDetectorVal = document.getElementById("adminDetectorVal");
const adminOcrVal = document.getElementById("adminOcrVal");
const adminStorageVal = document.getElementById("adminStorageVal");
const adminCountriesVal = document.getElementById("adminCountriesVal");
const adminCacheVal = document.getElementById("adminCacheVal");
const selectedMediaChip = document.getElementById("selectedMediaChip");
const selectedMediaName = document.getElementById("selectedMediaName");
const changeMediaBtn = document.getElementById("changeMediaBtn");
const selectImageTriggerBtn = document.getElementById("selectImageTriggerBtn");
const videoDropZone = document.getElementById("videoDropZone");
const videoDropSub = document.getElementById("videoDropSub");
const selectVideoTriggerBtn = document.getElementById("selectVideoTriggerBtn");
const usersList = document.getElementById("usersList");
const refreshUsersBtn = document.getElementById("refreshUsersBtn");
const authAuditLogsList = document.getElementById("authAuditLogsList");
const refreshAuthAuditBtn = document.getElementById("refreshAuthAuditBtn");
const activeSiteSelect = document.getElementById("activeSiteSelect");
const refreshSitesBtn = document.getElementById("refreshSitesBtn");
const newSiteIdInput = document.getElementById("newSiteIdInput");
const newSiteNameInput = document.getElementById("newSiteNameInput");
const newSiteAddressInput = document.getElementById("newSiteAddressInput");
const newSiteCapacityInput = document.getElementById("newSiteCapacityInput");
const createSiteBtn = document.getElementById("createSiteBtn");
const siteSummaryPanel = document.getElementById("siteSummaryPanel");
const sitesList = document.getElementById("sitesList");
const newUserUsername = document.getElementById("newUserUsername");
const newUserDisplayName = document.getElementById("newUserDisplayName");
const newUserPassword = document.getElementById("newUserPassword");
const newUserRole = document.getElementById("newUserRole");
const createUserBtn = document.getElementById("createUserBtn");
const userMgmtMsg = document.getElementById("userMgmtMsg");
const camerasGrid = document.getElementById("camerasGrid");
const refreshCamerasBtn = document.getElementById("refreshCamerasBtn");
const camIdInput = document.getElementById("camIdInput");
const camNameInput = document.getElementById("camNameInput");
const camUrlInput = document.getElementById("camUrlInput");
const camDirectionSelect = document.getElementById("camDirectionSelect");
const camAutoBarrierCheck = document.getElementById("camAutoBarrierCheck");
const addCameraBtn = document.getElementById("addCameraBtn");
const cameraDispatchMsg = document.getElementById("cameraDispatchMsg");
const tariffGraceInput = document.getElementById("tariffGraceInput");
const tariffHourlyInput = document.getElementById("tariffHourlyInput");
const tariffDailyMaxInput = document.getElementById("tariffDailyMaxInput");
const tariffVipFreeCheck = document.getElementById("tariffVipFreeCheck");
const saveTariffBtn = document.getElementById("saveTariffBtn");
const tariffStatusMsg = document.getElementById("tariffStatusMsg");
const analyticsSummaryStrip = document.getElementById("analyticsSummaryStrip");
const analyticsChartBars = document.getElementById("analyticsChartBars");
const analyticsSvgChart = document.getElementById("analyticsSvgChart");
const refreshAnalyticsBtn = document.getElementById("refreshAnalyticsBtn");
const downloadParkingCsvBtn = document.getElementById("downloadParkingCsvBtn");
const alReviewedList = document.getElementById("alReviewedList");
const alReviewMsg = document.getElementById("alReviewMsg");
const exportReviewedBtn = document.getElementById("exportReviewedBtn");
const themeToggleBtn = document.getElementById("themeToggleBtn");
const highContrastBtn = document.getElementById("highContrastBtn");
const soundToggleBtn = document.getElementById("soundToggleBtn");
const sidebarCollapseBtn = document.getElementById("sidebarCollapseBtn");
const quickSettingsBtn = document.getElementById("quickSettingsBtn");
const quickSettingsPopover = document.getElementById("quickSettingsPopover");
const accentPickButtons = Array.from(document.querySelectorAll("[data-accent-pick]"));
const toastContainer = document.getElementById("toastContainer");
const corridorPlateInput = document.getElementById("corridorPlateInput");
const corridorCheckpointInput = document.getElementById("corridorCheckpointInput");
const corridorEntryBtn = document.getElementById("corridorEntryBtn");
const corridorExitBtn = document.getElementById("corridorExitBtn");
const refreshCorridorBtn = document.getElementById("refreshCorridorBtn");
const corridorSummaryStrip = document.getElementById("corridorSummaryStrip");
const corridorResultMsg = document.getElementById("corridorResultMsg");
const journeyCamInput = document.getElementById("journeyCamInput");
const journeyPlateInput = document.getElementById("journeyPlateInput");
const journeyRecordBtn = document.getElementById("journeyRecordBtn");
const journeyQueryPlateInput = document.getElementById("journeyQueryPlateInput");
const journeyQueryBtn = document.getElementById("journeyQueryBtn");
const journeyTimelineList = document.getElementById("journeyTimelineList");
const enfZoneInput = document.getElementById("enfZoneInput");
const enfTypeSelect = document.getElementById("enfTypeSelect");
const enfFineInput = document.getElementById("enfFineInput");
const enfRegisterRuleBtn = document.getElementById("enfRegisterRuleBtn");
const enfExemptPlateInput = document.getElementById("enfExemptPlateInput");
const enfAddExemptBtn = document.getElementById("enfAddExemptBtn");
const enfRuleMsg = document.getElementById("enfRuleMsg");
const enfEvalZoneInput = document.getElementById("enfEvalZoneInput");
const enfEvalPlateInput = document.getElementById("enfEvalPlateInput");
const enfSignalSelect = document.getElementById("enfSignalSelect");
const enfEvaluateBtn = document.getElementById("enfEvaluateBtn");
const refreshEnfBtn = document.getElementById("refreshEnfBtn");
const enfSummaryStrip = document.getElementById("enfSummaryStrip");
const enfTicketsList = document.getElementById("enfTicketsList");
const tollPlateInput = document.getElementById("tollPlateInput");
const tollClassSelect = document.getElementById("tollClassSelect");
const tollBalanceInput = document.getElementById("tollBalanceInput");
const tollRegisterBtn = document.getElementById("tollRegisterBtn");
const tollTopupPlateInput = document.getElementById("tollTopupPlateInput");
const tollTopupAmountInput = document.getElementById("tollTopupAmountInput");
const tollTopupBtn = document.getElementById("tollTopupBtn");
const tollPassPlateInput = document.getElementById("tollPassPlateInput");
const tollPassageBtn = document.getElementById("tollPassageBtn");
const refreshTollBtn = document.getElementById("refreshTollBtn");
const tollResultMsg = document.getElementById("tollResultMsg");
const tollSummaryStrip = document.getElementById("tollSummaryStrip");
const whTestPlateInput = document.getElementById("whTestPlateInput");
const whTestNoteInput = document.getElementById("whTestNoteInput");
const sendTestWebhookBtn = document.getElementById("sendTestWebhookBtn");
const replayWebhooksBtn = document.getElementById("replayWebhooksBtn");
const refreshWebhooksBtn = document.getElementById("refreshWebhooksBtn");
const whSummaryStrip = document.getElementById("whSummaryStrip");
const whDeliveriesList = document.getElementById("whDeliveriesList");
const tamperCamIdInput = document.getElementById("tamperCamIdInput");
const tamperFileInput = document.getElementById("tamperFileInput");
const tamperCalibrateCheck = document.getElementById("tamperCalibrateCheck");
const checkTamperBtn = document.getElementById("checkTamperBtn");
const refreshTamperBtn = document.getElementById("refreshTamperBtn");
const tamperResultMsg = document.getElementById("tamperResultMsg");
const tamperAlertsList = document.getElementById("tamperAlertsList");
const subPlateInput = document.getElementById("subPlateInput");
const subHolderInput = document.getElementById("subHolderInput");
const subDaysInput = document.getElementById("subDaysInput");
const addSubBtn = document.getElementById("addSubBtn");
const refreshSubsBtn = document.getElementById("refreshSubsBtn");
const subStatusMsg = document.getElementById("subStatusMsg");
const subscriptionsList = document.getElementById("subscriptionsList");
const receiptModal = document.getElementById("receiptModal");
const receiptBody = document.getElementById("receiptBody");
const printReceiptBtn = document.getElementById("printReceiptBtn");
const closeReceiptBtn = document.getElementById("closeReceiptBtn");
const fleetPlateInput = document.getElementById("fleetPlateInput");
const fleetCarrierInput = document.getElementById("fleetCarrierInput");
const fleetZoneSelect = document.getElementById("fleetZoneSelect");
const fleetCheckInBtn = document.getElementById("fleetCheckInBtn");
const fleetCheckOutBtn = document.getElementById("fleetCheckOutBtn");
const refreshFleetBtn = document.getElementById("refreshFleetBtn");
const fleetSummaryStrip = document.getElementById("fleetSummaryStrip");
const fleetResultMsg = document.getElementById("fleetResultMsg");
const lezPlateInput = document.getElementById("lezPlateInput");
const lezDayInput = document.getElementById("lezDayInput");
const lezInspectBtn = document.getElementById("lezInspectBtn");
const refreshLezBtn = document.getElementById("refreshLezBtn");
const lezSummaryStrip = document.getElementById("lezSummaryStrip");
const lezResultMsg = document.getElementById("lezResultMsg");
const batchFilesInput = document.getElementById("batchFilesInput");
const runBatchScanBtn = document.getElementById("runBatchScanBtn");
const exportBatchCsvBtn = document.getElementById("exportBatchCsvBtn");
const batchScanStatus = document.getElementById("batchScanStatus");
const batchScanResults = document.getElementById("batchScanResults");
const wlBulkInput = document.getElementById("wlBulkInput");
const wlBulkDefaultCategory = document.getElementById("wlBulkDefaultCategory");
const wlBulkImportBtn = document.getElementById("wlBulkImportBtn");
const wlBulkStatusMsg = document.getElementById("wlBulkStatusMsg");
const refreshShadowBtn = document.getElementById("refreshShadowBtn");
const clearShadowBtn = document.getElementById("clearShadowBtn");
const shadowSummaryStrip = document.getElementById("shadowSummaryStrip");
const shadowRecordsList = document.getElementById("shadowRecordsList");
const driftBrightnessInput = document.getElementById("driftBrightnessInput");
const driftContrastInput = document.getElementById("driftContrastInput");
const driftConfInput = document.getElementById("driftConfInput");
const runDriftEvalBtn = document.getElementById("runDriftEvalBtn");
const driftResultMsg = document.getElementById("driftResultMsg");
const scanVideoAnalyticsBtn = document.getElementById("scanVideoAnalyticsBtn");
const videoAnalyticsStrip = document.getElementById("videoAnalyticsStrip");
const liveStreamStatusPill = document.getElementById("liveStreamStatusPill");
const desktopNotifyBtn = document.getElementById("desktopNotifyBtn");
const liveEventFeedStrip = document.getElementById("liveEventFeedStrip");
const langToggleBtn = document.getElementById("langToggleBtn");
const changeMyPwdBtn = document.getElementById("changeMyPwdBtn");
const changePasswordModal = document.getElementById("changePasswordModal");
const currentPwdInput = document.getElementById("currentPwdInput");
const newSelfPwdInput = document.getElementById("newSelfPwdInput");
const selfPwdMsg = document.getElementById("selfPwdMsg");
const submitSelfPwdBtn = document.getElementById("submitSelfPwdBtn");
const closePwdModalBtn = document.getElementById("closePwdModalBtn");
const adminResetUserInput = document.getElementById("adminResetUserInput");
const adminResetPwdInput = document.getElementById("adminResetPwdInput");
const adminResetPwdBtn = document.getElementById("adminResetPwdBtn");
const parkingZoneSelect = document.getElementById("parkingZoneSelect");
const parkingZonesList = document.getElementById("parkingZonesList");
const refreshZonesBtn = document.getElementById("refreshZonesBtn");
const zoneIdInput = document.getElementById("zoneIdInput");
const zoneNameInput = document.getElementById("zoneNameInput");
const zoneCapInput = document.getElementById("zoneCapInput");
const saveZoneBtn = document.getElementById("saveZoneBtn");
const zoneStatusMsg = document.getElementById("zoneStatusMsg");
const visitorPlateInput = document.getElementById("visitorPlateInput");
const visitorNameInput = document.getElementById("visitorNameInput");
const visitorZoneInput = document.getElementById("visitorZoneInput");
const visitorHoursInput = document.getElementById("visitorHoursInput");
const addVisitorBtn = document.getElementById("addVisitorBtn");
const refreshVisitorsBtn = document.getElementById("refreshVisitorsBtn");
const visitorStatusMsg = document.getElementById("visitorStatusMsg");
const visitorsList = document.getElementById("visitorsList");
const globalPlateSearchBtn = document.getElementById("globalPlateSearchBtn");
const vehicleProfileModal = document.getElementById("vehicleProfileModal");
const vehicleProfilePlateInput = document.getElementById("vehicleProfilePlateInput");
const vehicleProfileSearchBtn = document.getElementById("vehicleProfileSearchBtn");
const vehicleProfileBody = document.getElementById("vehicleProfileBody");
const printVehicleProfileBtn = document.getElementById("printVehicleProfileBtn");
const closeVehicleProfileBtn = document.getElementById("closeVehicleProfileBtn");
const shiftOperatorInput = document.getElementById("shiftOperatorInput");
const shiftOpeningCashInput = document.getElementById("shiftOpeningCashInput");
const openShiftBtn = document.getElementById("openShiftBtn");
const refreshShiftsBtn = document.getElementById("refreshShiftsBtn");
const shiftStatusMsg = document.getElementById("shiftStatusMsg");
const shiftsList = document.getElementById("shiftsList");
const refreshCamHistoryBtn = document.getElementById("refreshCamHistoryBtn");
const cameraHistoryList = document.getElementById("cameraHistoryList");
const anomRuleIdInput = document.getElementById("anomRuleIdInput");
const anomRuleTypeSelect = document.getElementById("anomRuleTypeSelect");
const anomThresholdInput = document.getElementById("anomThresholdInput");
const addAnomRuleBtn = document.getElementById("addAnomRuleBtn");
const evalAnomRulesBtn = document.getElementById("evalAnomRulesBtn");
const anomRulesList = document.getElementById("anomRulesList");
const anomAlertsList = document.getElementById("anomAlertsList");
const notifTelegramTokenInput = document.getElementById("notifTelegramTokenInput");
const notifTelegramChatInput = document.getElementById("notifTelegramChatInput");
const notifSmtpHostInput = document.getElementById("notifSmtpHostInput");
const notifSmtpPortInput = document.getElementById("notifSmtpPortInput");
const notifSmtpUserInput = document.getElementById("notifSmtpUserInput");
const notifSmtpPassInput = document.getElementById("notifSmtpPassInput");
const notifSmtpToInput = document.getElementById("notifSmtpToInput");
const saveNotificationsBtn = document.getElementById("saveNotificationsBtn");
const testNotificationsBtn = document.getElementById("testNotificationsBtn");
const notificationsStatusStrip = document.getElementById("notificationsStatusStrip");
const notificationsHistoryList = document.getElementById("notificationsHistoryList");
const notifTemplateInput = document.getElementById("notifTemplateInput");
const notifFailedOnlyCheck = document.getElementById("notifFailedOnlyCheck");
const ledDisplayPanel = document.getElementById("ledDisplayPanel");
const ledBoardLine1 = document.getElementById("ledBoardLine1");
const ledBoardLine2 = document.getElementById("ledBoardLine2");
const barrierArmIndicator = document.getElementById("barrierArmIndicator");
const gatePulseBtn = document.getElementById("gatePulseBtn");
const gateRelayUrlInput = document.getElementById("gateRelayUrlInput");
const gateDryRunCheck = document.getElementById("gateDryRunCheck");
const saveGateBridgeBtn = document.getElementById("saveGateBridgeBtn");
const gateBridgeHistoryList = document.getElementById("gateBridgeHistoryList");
const refreshDiagnosticsBtn = document.getElementById("refreshDiagnosticsBtn");
const downloadBackupZipBtn = document.getElementById("downloadBackupZipBtn");
const diagnosticsSummaryStrip = document.getElementById("diagnosticsSummaryStrip");
const diagnosticsDetailsList = document.getElementById("diagnosticsDetailsList");
const dbEngineStatusStrip = document.getElementById("dbEngineStatusStrip");
const runDbIntegrityBtn = document.getElementById("runDbIntegrityBtn");
const createDbSnapshotBtn = document.getElementById("createDbSnapshotBtn");
const dbIntegrityStatusStrip = document.getElementById("dbIntegrityStatusStrip");
const dbSnapshotsList = document.getElementById("dbSnapshotsList");
const cloudOcrProviderSelect = document.getElementById("cloudOcrProviderSelect");
const cloudOcrUrlInput = document.getElementById("cloudOcrUrlInput");
const cloudOcrApiKeyInput = document.getElementById("cloudOcrApiKeyInput");
const saveCloudOcrBtn = document.getElementById("saveCloudOcrBtn");
const testCloudOcrBtn = document.getElementById("testCloudOcrBtn");
const cloudOcrStatusStrip = document.getElementById("cloudOcrStatusStrip");
const cloudOcrStatsStrip = document.getElementById("cloudOcrStatsStrip");
const refreshUptimeBtn = document.getElementById("refreshUptimeBtn");
const probeUptimeBtn = document.getElementById("probeUptimeBtn");
const uptimeStatusStrip = document.getElementById("uptimeStatusStrip");
const uptimeHeartbeatsList = document.getElementById("uptimeHeartbeatsList");
const dbAuditPageInfo = document.getElementById("dbAuditPageInfo");
const dbAuditPagePrevBtn = document.getElementById("dbAuditPagePrevBtn");
const dbAuditPageNextBtn = document.getElementById("dbAuditPageNextBtn");
let dbAuditPageCursor = 1;
let lastBatchRows = [];
let desktopNotifyEnabled = false;
let sseAbortController = null;
let lastStreamEventId = 0;
const recentStreamLines = [];

let soundAlertsEnabled = true;

let selectedImageFile = null;
let selectedVideoFile = null;
let currentAuthUser = null;
const ADMIN_ONLY_NAVS = new Set(["dashboard", "audit", "watchlist", "enforcement", "toll", "health", "model-health", "active-learning", "tools", "plugins"]);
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

function isAdminUser() {
  return Boolean(currentAuthUser && currentAuthUser.role === "admin");
}

function updateMediaChip(fileName) {
  if (!selectedMediaChip || !selectedMediaName) return;
  if (fileName) {
    selectedMediaName.textContent = fileName;
    selectedMediaChip.classList.remove("hidden");
  } else {
    selectedMediaName.textContent = "";
    selectedMediaChip.classList.add("hidden");
  }
}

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
  if (scannerView && scannerView.dataset.pageMode !== "dashboard") {
    scannerView.dataset.pageMode = tabId === "videoTab"
      ? "video"
      : (tabId === "cameraTab" ? "camera" : "image");
  }
  if (tabId === "imageTab") {
    updateMediaChip(selectedImageFile ? selectedImageFile.name : "");
  } else if (tabId === "videoTab") {
    updateMediaChip(selectedVideoFile ? selectedVideoFile.name : "");
  } else {
    updateMediaChip("");
  }
}

const STAGE_TITLES_BY_NAV = {
  dashboard: "Kamera_1 · Canlı Optik Sahne",
  image: "Görsel Tarama · Araç Fotoğrafı Analizi",
  video: "Kamera & Video Takip · 30 FPS Akış",
  camera: "Webcam Kapısı · Canlı Kamera Akışı",
};

function syncCountryDropdowns(sourceSelect) {
  if (!countrySelect || !pageCountrySelect) return;
  if (pageCountrySelect.options.length === 0) {
    pageCountrySelect.innerHTML = countrySelect.innerHTML;
  }
  if (sourceSelect === pageCountrySelect) {
    countrySelect.value = pageCountrySelect.value;
  } else {
    pageCountrySelect.value = countrySelect.value;
  }
}

syncCountryDropdowns(countrySelect);
if (countrySelect) {
  countrySelect.addEventListener("change", () => syncCountryDropdowns(countrySelect));
}
if (pageCountrySelect) {
  pageCountrySelect.addEventListener("change", () => syncCountryDropdowns(pageCountrySelect));
}

const SCANNER_PAGE_SUBTITLES = {
  dashboard: "ANPR plaka tanıma, canlı takip, bariyer ve ücret yönetimi",
  image: "Araç fotoğrafı yükleyip plaka tespiti, kalite kontrolü ve gizleme yapın",
  video: "30 FPS canlı keyframe takipli video akışı ve toplu kare analizi",
  camera: "Canlı webcam akışı üzerinden tekil veya otomatik plaka taraması",
};

const SCANNER_PAGE_HEADINGS = {
  dashboard: "Otopark Yönetim Paneli",
  image: "Görsel Plaka Tarama",
  video: "Kamera & Video Takip",
  camera: "Webcam Kapısı",
};

function switchWorkspaceView(navKey, viewId, tabId, titleText) {
  let activeNav = navKey || "dashboard";
  let targetView = viewId;
  let targetTab = tabId;
  let targetTitle = titleText;
  if (currentAuthUser && currentAuthUser.role !== "admin" && ADMIN_ONLY_NAVS.has(activeNav)) {
    activeNav = "image";
    targetView = "scannerView";
    targetTab = "imageTab";
    targetTitle = "Görsel Plaka Tarama";
  }
  if (dashboardOverviewHeader) {
    dashboardOverviewHeader.classList.toggle("hidden", activeNav !== "dashboard");
  }
  if (targetView) {
    document.querySelectorAll(".view-panel").forEach((p) => {
      p.classList.toggle("hidden", p.id !== targetView);
    });
    const heroNav = (activeNav === "image" || activeNav === "video" || activeNav === "camera")
      ? "dashboard"
      : activeNav;
    document.querySelectorAll(".view-nav-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.nav === heroNav);
    });
    const crumbEl = document.getElementById("topbarSectionCrumb");
    document.querySelectorAll(".sidebar-link").forEach((b) => {
      const isActive = b.dataset.nav === activeNav;
      b.classList.toggle("active", isActive);
      if (isActive) {
        const grp = b.closest(".sidebar-group");
        if (grp && grp.classList.contains("collapsed")) {
          setSidebarGroupCollapsed(grp, false);
        }
        if (crumbEl && grp) {
          const secLabel = grp.querySelector(".sidebar-section-label");
          if (secLabel) {
            crumbEl.textContent = `${secLabel.textContent.trim().toUpperCase()} \u203a`;
          }
        }
      }
    });
  }
  if (targetView === "scannerView") {
    const mode = SCANNER_PAGE_HEADINGS[activeNav] ? activeNav : "dashboard";
    if (scannerView) scannerView.dataset.pageMode = mode;
    if (scannerPageBanner) scannerPageBanner.classList.toggle("hidden", mode === "dashboard");
    if (scannerPageTitle) scannerPageTitle.textContent = SCANNER_PAGE_HEADINGS[mode];
    if (scannerPageSubtitle) scannerPageSubtitle.textContent = SCANNER_PAGE_SUBTITLES[mode];
    if (stageCardTitle && STAGE_TITLES_BY_NAV[mode]) {
      stageCardTitle.textContent = STAGE_TITLES_BY_NAV[mode];
    }
  }
  if (targetTab) {
    activateSourceTab(targetTab);
  }
  if (targetTitle && topbarTitle) {
    topbarTitle.textContent = targetTitle;
  }
  if (targetView === "parkingView") {
    loadParkingStatus();
    loadParkingZones();
    loadVisitorPasses();
    loadParkingReservations();
    loadRecentTickets();
    loadFavoritePlates();
    loadShiftsList();
    loadGateBridgeStatus();
    if (isAdminUser()) {
      loadParkingTariff();
      loadParkingAnalytics();
      loadParkingSubscriptions();
    }
  } else if (targetView === "camerasView") {
    loadCamerasList();
    loadCameraWall();
    loadCameraHistory();
  } else if (targetView === "corridorView") {
    loadCorridorSummary();
  } else if (targetView === "fleetLezView") {
    loadFleetSummary();
    loadLezSummary();
  } else if (targetView === "operatorHubView") {
    loadOperatorHub();
  } else if (targetView === "slotMapView") {
    loadSlotMap();
  } else if (targetView === "evChargingView") {
    loadEvStation();
  } else if (targetView === "carWashView") {
    loadCarWashQueue();
  } else if (targetView === "vouchersView") {
    loadVouchers();
  } else if (targetView === "emergencyView") {
    loadEmergencyStatus();
  } else if (targetView === "inspectionsView") {
    loadInspectionsSummary();
  } else if (targetView === "retrievalView") {
    loadRetrievalBoard();
  } else if (targetView === "corporateView") {
    loadCorporateBilling();
  } else if (targetView === "clearanceView") {
    loadClearanceSummary();
  } else if (targetView === "surgePricingView") {
    loadSurgeRules();
  } else if (targetView === "posLedgerView") {
    loadPosLedger();
  } else if (targetView === "assetMaintView") {
    loadAssetTickets();
  } else if (targetView === "deliveriesView") {
    loadDeliveries();
  } else if (targetView === "baySharingView") {
    loadBaySharing();
  } else if (targetView === "disputesView") {
    loadDisputes();
  } else if (targetView === "environmentView") {
    loadEnvironment();
  } else if (targetView === "abandonedView") {
    loadAbandonedCases();
  } else if (targetView === "accessibilityView") {
    loadAccessibility();
  } else if (isAdminUser()) {
    if (targetView === "operationsView") {
      loadAuditSummary();
      loadRecentAudit();
    } else if (targetView === "watchlistView") {
      loadWatchlist();
    } else if (targetView === "enforcementView") {
      loadEnforcementPanel();
    } else if (targetView === "tollView") {
      loadTollSummary();
    } else if (targetView === "healthMonitorView") {
      loadWebhookDeliveries();
      loadTamperAlerts();
      loadAnomalyRules();
      loadNotificationChannels();
    } else if (targetView === "modelHealthView") {
      loadShadowPanel();
    } else if (targetView === "activeLearningView") {
      loadActiveLearningQueue();
    } else if (targetView === "toolsView") {
      loadRuntimeTelemetry();
      loadUsersList();
      loadSitesList();
      loadCloudOcrStatus();
      loadUptimeStatus();
      loadSystemDiagnostics();
    } else if (targetView === "pluginsView") {
      loadPluginsManager();
    }
  }
  closeMobileSidebar();
}

document
  .querySelectorAll(".view-nav-btn, .sidebar-link, .quick-nav-card, .page-back-btn")
  .forEach((btn) => {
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

const SIDEBAR_GROUPS_KEY = "pv_sidebar_groups";
const SIDEBAR_PINS_KEY = "pv_sidebar_pins";
const DEFAULT_COLLAPSED_GROUPS = new Set(["facility", "commerce", "campus"]);
const MAX_SIDEBAR_PINS = 6;
const sidebarPinnedWrap = document.getElementById("sidebarPinnedWrap");
const sidebarPinnedList = document.getElementById("sidebarPinnedList");

function readSidebarCollapsedGroups() {
  try {
    const raw = window.localStorage ? window.localStorage.getItem(SIDEBAR_GROUPS_KEY) : null;
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return new Set(parsed);
    }
  } catch (_err) {}
  return new Set(DEFAULT_COLLAPSED_GROUPS);
}

function saveSidebarCollapsedGroups(groupSet) {
  try {
    if (window.localStorage) {
      window.localStorage.setItem(SIDEBAR_GROUPS_KEY, JSON.stringify(Array.from(groupSet)));
    }
  } catch (_err) {}
}

function setSidebarGroupCollapsed(groupEl, collapsed, persist = true) {
  if (!groupEl) return;
  groupEl.classList.toggle("collapsed", Boolean(collapsed));
  const toggleBtn = groupEl.querySelector(".sidebar-section-toggle");
  if (toggleBtn) toggleBtn.setAttribute("aria-expanded", String(!collapsed));
  if (persist && groupEl.dataset.groupId) {
    const saved = readSidebarCollapsedGroups();
    if (collapsed) saved.add(groupEl.dataset.groupId);
    else saved.delete(groupEl.dataset.groupId);
    saveSidebarCollapsedGroups(saved);
  }
}

function updateSidebarGroupCounts() {
  document.querySelectorAll(".sidebar-group").forEach((groupEl) => {
    const countEl = groupEl.querySelector(".sidebar-group-count");
    if (!countEl) return;
    const visible = Array.from(groupEl.querySelectorAll(".sidebar-link"))
      .filter((el) => !el.classList.contains("role-hidden")).length;
    countEl.textContent = String(visible);
  });
}

function initSidebarAccordion() {
  const savedCollapsed = readSidebarCollapsedGroups();
  document.querySelectorAll(".sidebar-group").forEach((groupEl) => {
    const gid = groupEl.dataset.groupId || "";
    const hasActive = Boolean(groupEl.querySelector(".sidebar-link.active"));
    setSidebarGroupCollapsed(groupEl, !hasActive && savedCollapsed.has(gid), false);
    const toggleBtn = groupEl.querySelector(".sidebar-section-toggle");
    if (toggleBtn) {
      toggleBtn.addEventListener("click", () => {
        setSidebarGroupCollapsed(groupEl, !groupEl.classList.contains("collapsed"), true);
      });
    }
  });
  updateSidebarGroupCounts();
}

function readSidebarPins() {
  try {
    const raw = window.localStorage ? window.localStorage.getItem(SIDEBAR_PINS_KEY) : null;
    if (raw) {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed)) return parsed.filter((x) => typeof x === "string").slice(0, MAX_SIDEBAR_PINS);
    }
  } catch (_err) {}
  return [];
}

function saveSidebarPins(pins) {
  try {
    if (window.localStorage) {
      window.localStorage.setItem(SIDEBAR_PINS_KEY, JSON.stringify(pins.slice(0, MAX_SIDEBAR_PINS)));
    }
  } catch (_err) {}
}

function renderSidebarPins() {
  const pins = readSidebarPins();
  const pinSet = new Set(pins);
  document.querySelectorAll(".sidebar-link").forEach((link) => {
    const pinEl = link.querySelector(".sidebar-pin-btn");
    const navKey = link.dataset.nav || "";
    if (pinEl) {
      const isPinned = pinSet.has(navKey);
      pinEl.classList.toggle("pinned", isPinned);
      pinEl.textContent = isPinned ? "\u2605" : "\u2606";
      pinEl.setAttribute("aria-pressed", String(isPinned));
    }
  });
  if (!sidebarPinnedWrap || !sidebarPinnedList) return;
  const visibleItems = pins
    .map((navKey) => document.querySelector(`.sidebar-link[data-nav="${navKey}"]`))
    .filter((el) => el && !el.classList.contains("role-hidden"));
  sidebarPinnedWrap.classList.toggle("hidden", visibleItems.length === 0);
  sidebarPinnedList.innerHTML = visibleItems
    .map((el) => {
      const navKey = escapeHtml(el.dataset.nav || "");
      const labelEl = el.querySelector("span");
      const labelText = escapeHtml(labelEl ? labelEl.textContent.trim() : navKey);
      return `<button type="button" class="sidebar-pinned-chip" data-pin-jump="${navKey}">&#9733; ${labelText}</button>`;
    })
    .join("");
}

function toggleSidebarPin(navKey) {
  if (!navKey) return;
  const pins = readSidebarPins();
  const idx = pins.indexOf(navKey);
  if (idx >= 0) {
    pins.splice(idx, 1);
  } else {
    if (pins.length >= MAX_SIDEBAR_PINS) pins.shift();
    pins.push(navKey);
  }
  saveSidebarPins(pins);
  renderSidebarPins();
}

function initSidebarPins() {
  document.querySelectorAll(".sidebar-link").forEach((link) => {
    const navKey = link.dataset.nav || "";
    if (!navKey || link.querySelector(".sidebar-pin-btn")) return;
    const pinBtn = document.createElement("span");
    pinBtn.setAttribute("role", "button");
    pinBtn.setAttribute("tabindex", "0");
    pinBtn.className = "sidebar-pin-btn";
    pinBtn.title = "Sık kullanılanlara ekle veya çıkar";
    pinBtn.textContent = "\u2606";
    pinBtn.addEventListener("click", (ev) => {
      ev.stopPropagation();
      ev.preventDefault();
      toggleSidebarPin(navKey);
    });
    pinBtn.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter" || ev.key === " ") {
        ev.stopPropagation();
        ev.preventDefault();
        toggleSidebarPin(navKey);
      }
    });
    link.appendChild(pinBtn);
  });
  if (sidebarPinnedList) {
    sidebarPinnedList.addEventListener("click", (ev) => {
      const chip = ev.target.closest("button[data-pin-jump]");
      if (!chip) return;
      const targetNav = chip.getAttribute("data-pin-jump");
      const targetLink = targetNav ? document.querySelector(`.sidebar-link[data-nav="${targetNav}"]`) : null;
      if (targetLink) targetLink.click();
    });
  }
  renderSidebarPins();
}

initSidebarAccordion();
initSidebarPins();

if (sidebarSearch) {
  sidebarSearch.addEventListener("input", () => {
    const needle = (sidebarSearch.value || "").trim().toLowerCase();
    const savedCollapsed = readSidebarCollapsedGroups();
    document.querySelectorAll(".sidebar-group").forEach((groupEl) => {
      let matchCount = 0;
      groupEl.querySelectorAll(".sidebar-link").forEach((link) => {
        const text = (link.textContent || "").toLowerCase();
        const isMatch = !needle || text.includes(needle);
        link.classList.toggle("hidden", !isMatch);
        if (isMatch && !link.classList.contains("role-hidden")) matchCount += 1;
      });
      if (needle) {
        groupEl.classList.toggle("hidden", matchCount === 0);
        if (matchCount > 0) setSidebarGroupCollapsed(groupEl, false, false);
      } else {
        groupEl.classList.remove("hidden");
        const gid = groupEl.dataset.groupId || "";
        const hasActive = Boolean(groupEl.querySelector(".sidebar-link.active"));
        setSidebarGroupCollapsed(groupEl, !hasActive && savedCollapsed.has(gid), false);
      }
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

function updateHeroSystemClock() {
  const clockEl = document.getElementById("heroSystemClock");
  if (!clockEl) return;
  try {
    clockEl.textContent = new Date().toLocaleTimeString("tr-TR", {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    });
  } catch (_err) {
    clockEl.textContent = new Date().toISOString().slice(11, 19);
  }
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
      if (connStatusLabel) {
        connStatusLabel.textContent = "model eksik";
      }
      statusMsg.textContent =
        "Modeller yüklü değil (503). start_api.bat veya export_models ile ONNX modellerini oluşturun.";
    }
  } catch (_err) {
    readyPill.textContent = "Server Offline";
    readyPill.className = "status-pill status-warn";
  }
}

async function loadServiceInfo() {
  if (!isAdminUser()) return;
  try {
    const resp = await fetch("/v1/info", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const info = await resp.json();
    if (runtimeInfoBadge) {
      runtimeInfoBadge.textContent =
        `Backend: ${info.inference_backend} | Audit: ${info.audit_storage_backend}`;
    }
    if (kpiCountriesCount) {
      kpiCountriesCount.textContent = `Countries: ${info.registered_countries_count}`;
    }
    if (adminBackendVal) adminBackendVal.textContent = String(info.inference_backend || "--");
    if (adminDetectorVal) adminDetectorVal.textContent = String(info.detector_model || "--");
    if (adminOcrVal) adminOcrVal.textContent = String(info.ocr_model || "--");
    if (adminStorageVal) adminStorageVal.textContent = String(info.audit_storage_backend || "--");
    if (adminCountriesVal) {
      adminCountriesVal.textContent = `${info.registered_countries_count || 0} ülke`;
    }
  } catch (_err) {}
}

async function loadRuntimeTelemetry() {
  if (!isAdminUser()) return;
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
        if (kpiCacheRate) kpiCacheRate.textContent = `Cache hit: ${pct}%`;
        if (adminCacheVal) adminCacheVal.textContent = `${c.size}/${c.max_entries} (%${pct})`;
      } else {
        if (kpiCacheRate) kpiCacheRate.textContent = "Cache: disabled";
        if (adminCacheVal) adminCacheVal.textContent = "Devre Dışı";
      }
    }
    if (runtimeMetricsStrip) {
      runtimeMetricsStrip.textContent = `${reqText} | ${cacheText}`;
    }
  } catch (_err) {}
}

function renderLiveMovements(records) {
  if (!liveMovementsList) return;
  const list = records || [];
  if (list.length === 0) {
    liveMovementsList.innerHTML =
      '<div class="empty-state-box">'
      + '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6">'
      + '<path d="M12 8v4l3 3"/><circle cx="12" cy="12" r="9"/></svg>'
      + '<span>Henüz hareket kaydı yok.</span></div>';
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
        + `<div class="movement-plate-badge">`
        + `<span class="movement-plate-band">${safeCountry}</span>`
        + `<span class="movement-plate-text">${displayPlate}</span>`
        + `</div>`
        + `<span class="movement-sub">${safeTs} &middot; ${ms} ms</span>`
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

function showToast(title, message, variant) {
  if (!toastContainer) return;
  const item = document.createElement("div");
  const cls = variant === "err" || variant === "warn" || variant === "ok"
    ? `toast-${variant}`
    : "toast-info";
  item.className = `toast-item ${cls}`;
  item.innerHTML =
    `<strong>${escapeHtml(title)}</strong>`
    + `<span>${escapeHtml(message)}</span>`;
  toastContainer.appendChild(item);
  setTimeout(() => {
    item.remove();
  }, 4500);
}

function playAlertBeep() {
  if (!soundAlertsEnabled) return;
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctxAudio = new AudioCtx();
    const osc = ctxAudio.createOscillator();
    const gain = ctxAudio.createGain();
    osc.type = "sine";
    osc.frequency.setValueAtTime(880, ctxAudio.currentTime);
    gain.gain.setValueAtTime(0.08, ctxAudio.currentTime);
    osc.connect(gain);
    gain.connect(ctxAudio.destination);
    osc.start();
    osc.stop(ctxAudio.currentTime + 0.18);
  } catch (_err) {}
}

function applySidebarCollapsedPreference(collapsed) {
  const isCollapsed = Boolean(collapsed);
  document.body.classList.toggle("sidebar-collapsed", isCollapsed);
  if (sidebarCollapseBtn) {
    sidebarCollapseBtn.innerHTML = isCollapsed ? "&raquo;" : "&laquo;";
    sidebarCollapseBtn.title = isCollapsed ? "Kenar Çubuğunu Genişlet" : "Kenar Çubuğunu Daralt";
  }
  sidebarLinks.forEach((btn) => {
    const labelEl = btn.querySelector("span");
    if (labelEl && !btn.getAttribute("title")) {
      btn.setAttribute("title", labelEl.textContent.trim());
    }
  });
  try {
    if (window.localStorage) window.localStorage.setItem("pv_sidebar_collapsed", isCollapsed ? "1" : "0");
  } catch (_err) {}
}

function applyAccentPreference(accent) {
  const normalized = ["blue", "emerald", "purple", "amber", "rose"].includes(accent) ? accent : "blue";
  document.documentElement.dataset.accent = normalized;
  accentPickButtons.forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.accentPick === normalized);
  });
  try {
    if (window.localStorage) window.localStorage.setItem("pv_accent", normalized);
  } catch (_err) {}
}

function applyThemePreference(theme) {
  const mode = ["dark", "high-contrast"].includes(theme) ? theme : "light";
  document.documentElement.dataset.theme = mode;
  if (themeToggleBtn) {
    themeToggleBtn.textContent = mode === "dark" ? "Açık Tema" : "Koyu Tema";
  }
  if (highContrastBtn) {
    highContrastBtn.textContent = mode === "high-contrast" ? "Kontrast: Yüksek" : "Kontrast: Normal";
  }
  try {
    if (window.localStorage) window.localStorage.setItem("pv_theme", mode);
  } catch (_err) {}
}

function applySoundPreference(enabled) {
  soundAlertsEnabled = Boolean(enabled);
  if (soundToggleBtn) {
    soundToggleBtn.textContent = soundAlertsEnabled ? "Ses: Açık" : "Ses: Kapalı";
  }
  try {
    if (window.localStorage) {
      window.localStorage.setItem("pv_sound_enabled", soundAlertsEnabled ? "1" : "0");
    }
  } catch (_err) {}
}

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
    const alertText = alerts.join(" | ");
    wlAlertBanner.textContent = `WATCHLIST ALERT: ${alertText}`;
    wlAlertBanner.classList.remove("hidden");
    showToast("Tanımlı Plaka Uyarısı", alertText, "err");
    playAlertBeep();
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
  if (lastDetectedPlate) {
    applyOperatorScanAutomations(lastDetectedPlate);
  }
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
        <button type="button" class="mini-action-btn copy-plate-btn" data-copy-plate="${safePlateText}">Kopyala</button>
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
        <button type="button" class="mini-action-btn copy-plate-btn" data-copy-plate="${safeConsensusText}">Kopyala</button>
      </div>
    </div>
  `;
  }).join("");
}

if (platesContainer) {
  platesContainer.addEventListener("click", async (event) => {
    const copyBtn = event.target.closest("[data-copy-plate]");
    if (!copyBtn) return;
    const plateVal = copyBtn.dataset.copyPlate || "";
    if (!plateVal) return;
    try {
      if (navigator.clipboard && navigator.clipboard.writeText) {
        await navigator.clipboard.writeText(plateVal);
      }
      showToast("Kopyalandı", `${plateVal} panoya kopyalandı.`, "ok");
    } catch (_err) {
      showToast("Plaka", plateVal, "info");
    }
  });
}

function handleImageFile(file) {
  selectedImageFile = file;
  if (dropZone) dropZone.classList.add("compact");
  dropZoneSub.textContent = `Seçilen görsel: ${file.name}`;
  updateMediaChip(file.name);
  statusMsg.textContent = `Görsel hazır: ${file.name}. Taramak için Görseli Tara butonuna basın.`;
  const reader = new FileReader();
  reader.onload = () => {
    const img = new Image();
    img.onload = () => drawImageWithDetections(img, []);
    img.onerror = () => {
      statusMsg.textContent = `Seçilen görsel önizlenemedi: ${file.name}`;
    };
    img.src = reader.result;
  };
  reader.readAsDataURL(file);
}

imageInput.addEventListener("click", (e) => e.stopPropagation());
if (selectImageTriggerBtn) {
  selectImageTriggerBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    imageInput.value = "";
    imageInput.click();
  });
}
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

if (changeMediaBtn) {
  changeMediaBtn.addEventListener("click", () => {
    const isVideoMode = scannerView && scannerView.dataset.pageMode === "video";
    if (isVideoMode && videoInput) {
      videoInput.value = "";
      videoInput.click();
    } else if (imageInput) {
      imageInput.value = "";
      imageInput.click();
    }
  });
}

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
  if (isAdminUser()) {
    loadAuditSummary();
    loadRecentAudit();
    loadActiveLearningQueue();
    loadRuntimeTelemetry();
  }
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
      if (isAdminUser()) loadRuntimeTelemetry();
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

function handleVideoFile(file) {
  if (!file) return;
  selectedVideoFile = file;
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
  if (videoDropZone) videoDropZone.classList.add("compact");
  if (videoDropSub) videoDropSub.textContent = `Seçilen video: ${file.name}`;
  updateMediaChip(file.name);
  videoObjectUrl = URL.createObjectURL(file);
  hiddenVideo.src = videoObjectUrl;
  hiddenVideo.onloadeddata = () => {
    drawCurrentVideoFrameWithOverlay();
    statusMsg.textContent = `Video hazır: ${file.name}. Başlatmak için Canlı Oynat & Takip Et'e tıklayın.`;
    scanSummaryPill.textContent = "Video Ready";
  };
}

videoInput.addEventListener("click", (e) => e.stopPropagation());
if (selectVideoTriggerBtn) {
  selectVideoTriggerBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    videoInput.value = "";
    videoInput.click();
  });
}
if (videoDropZone) {
  videoDropZone.addEventListener("click", (e) => {
    if (e.target !== videoInput) {
      videoInput.value = "";
      videoInput.click();
    }
  });
  videoDropZone.addEventListener("dragover", (e) => {
    e.preventDefault();
    videoDropZone.classList.add("dragover");
  });
  videoDropZone.addEventListener("dragleave", () => videoDropZone.classList.remove("dragover"));
  videoDropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    videoDropZone.classList.remove("dragover");
    if (e.dataTransfer.files.length > 0) handleVideoFile(e.dataTransfer.files[0]);
  });
}
videoInput.addEventListener("change", () => {
  if (videoInput.files && videoInput.files.length > 0) handleVideoFile(videoInput.files[0]);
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
  const activeVideoFile = selectedVideoFile || (videoInput.files && videoInput.files[0]);
  if (!activeVideoFile) {
    statusMsg.textContent = "Önce bir video dosyası seçin veya sürükleyin.";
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
  const activeVideoFile = selectedVideoFile || (videoInput.files && videoInput.files[0]);
  if (!activeVideoFile) {
    statusMsg.textContent = "Önce bir video dosyası seçin veya sürükleyin.";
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
  const file = selectedVideoFile || (videoInput.files && videoInput.files[0]);
  if (!file) {
    statusMsg.textContent = "Önce bir video dosyası seçin veya sürükleyin.";
    return;
  }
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
  if (isAdminUser()) loadRuntimeTelemetry();
});

if (scanVideoAnalyticsBtn) {
  scanVideoAnalyticsBtn.addEventListener("click", async () => {
    const file = selectedVideoFile || (videoInput.files && videoInput.files[0]);
    if (!file) {
      statusMsg.textContent = "Önce bir video dosyası seçin veya sürükleyin.";
      return;
    }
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
    const country = countrySelect ? (countrySelect.value || null) : null;
    const frames = [];
    for (let i = 0; i < maxFrames; i++) {
      const targetTime = maxFrames === 1 ? 0 : (duration * 0.9 * i) / (maxFrames - 1);
      hiddenVideo.currentTime = targetTime;
      await new Promise((resolve) => {
        hiddenVideo.onseeked = () => resolve();
      });
      octx.drawImage(hiddenVideo, 0, 0, offscreen.width, offscreen.height);
      const b64 = offscreen.toDataURL("image/png").split(",")[1];
      frames.push({ image_base64: b64, mime_type: "image/png", country_code: country });
    }
    URL.revokeObjectURL(objectUrl);
    statusMsg.textContent = "Video trafik analitiği hesaplanıyor...";
    const resp = await fetch("/v1/predict/video/analytics", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        frames,
        fps: 10.0,
        pixels_per_meter: 20.0,
        speed_limit_kmh: 50.0,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      statusMsg.textContent = `Hata ${resp.status}: ${data.message || "Video analytics failed"}`;
      return;
    }
    if (data.stream_summary) renderVideoResult(data.stream_summary);
    const a = data.analytics || {};
    if (videoAnalyticsStrip) {
      videoAnalyticsStrip.classList.remove("hidden");
      videoAnalyticsStrip.textContent =
        `Trafik Analitiği: ${a.total_vehicles || 0} araç | Aşırı Hız: ${a.speeding_count || 0}`;
    }
    if (rawJson) rawJson.textContent = JSON.stringify(data, null, 2);
    showToast("Video Trafik Analitiği", `${a.total_vehicles || 0} araç analiz edildi`, "ok");
  });
}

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
  if (isAdminUser()) {
    loadAuditSummary();
    loadRecentAudit();
    loadActiveLearningQueue();
    loadRuntimeTelemetry();
  }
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
async function loadActiveLearningReviewed() {
  if (!alReviewedList || !isAdminUser()) return;
  try {
    const resp = await fetch("/v1/active-learning/reviewed?limit=20", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const records = data.records || [];
    if (records.length === 0) {
      alReviewedList.textContent = "Henüz etiketlenmiş örnek yok.";
      return;
    }
    alReviewedList.innerHTML = records
      .slice()
      .reverse()
      .map((r) => {
        const orig = escapeHtml(r.original_plate_text);
        const corr = escapeHtml(r.corrected_plate_text);
        const st = escapeHtml(r.status);
        const cls = r.status === "rejected" ? "cat-blocklist" : "cat-allowlist";
        return (
          `<div class="audit-item">`
          + `<span><strong>${corr}</strong> (ham: ${orig}) <span class="cat-pill ${cls}">${st}</span></span>`
          + `<span class="meta">${escapeHtml(r.country_code)}</span>`
          + `</div>`
        );
      })
      .join("");
  } catch (_err) {}
}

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
    } else {
      alQueueList.innerHTML = candidates
        .map((c) => {
          const safeId = escapeHtml(c.sample_id || "");
          const reasons = escapeHtml((c.reasons || []).join(", "));
          const score = escapeHtml((c.priority_score || 0).toFixed(2));
          const plateText = escapeHtml(c.plate_text || "");
          const countryCode = escapeHtml(c.country_code || "TR");
          return (
            `<div class="audit-item">`
            + `<span><strong>${plateText || "(empty)"}</strong> | ${countryCode} | ${reasons} <span class="badge">${score}</span></span>`
            + `<div class="movement-actions">`
            + `<input type="text" data-al-input="${safeId}" value="${plateText}" style="width: 120px;">`
            + `<button type="button" class="mini-action-btn" data-al-status="approved" data-al-id="${safeId}">Onayla</button>`
            + `<button type="button" class="mini-action-btn" data-al-status="corrected" data-al-id="${safeId}">Düzelt</button>`
            + `<button type="button" class="mini-action-btn" data-al-status="rejected" data-al-id="${safeId}">Reddet</button>`
            + `</div></div>`
          );
        })
        .join("");
    }
    await loadActiveLearningReviewed();
  } catch (_err) {
    alQueueList.textContent = "Failed to load active learning queue.";
  }
}

if (alQueueList) {
  alQueueList.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-al-status]");
    if (!btn) return;
    const sampleId = btn.dataset.alId || "";
    const status = btn.dataset.alStatus || "approved";
    const inputEl = alQueueList.querySelector(`[data-al-input="${CSS.escape(sampleId)}"]`);
    const correctedText = (inputEl ? inputEl.value : "").trim();
    const resp = await fetch("/v1/active-learning/review", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        sample_id: sampleId,
        status,
        corrected_plate_text: correctedText || null,
      }),
    });
    const data = await resp.json();
    if (alReviewMsg) {
      alReviewMsg.textContent = resp.ok
        ? `Kaydedildi: ${data.corrected_plate_text} [${data.status}]`
        : `Hata: ${data.message || resp.status}`;
    }
    await loadActiveLearningQueue();
  });
}

if (exportReviewedBtn) {
  exportReviewedBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/active-learning/reviewed/export", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ output_path: "reviewed_labels.jsonl" }),
    });
    const data = await resp.json();
    if (alReviewMsg) {
      alReviewMsg.textContent = resp.ok
        ? `Dışa aktarıldı (${data.exported_count} kayıt): ${data.output_path}`
        : `Hata: ${data.message || resp.status}`;
    }
  });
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
  dbAuditPageCursor = 1;
  loadRecentAudit();
});

async function loadPaginatedAuditPage(pageNum) {
  if (!isAdminUser()) return;
  const targetPage = Math.max(1, Number(pageNum || 1));
  const needle = (auditSearchPlate ? auditSearchPlate.value : "").trim();
  const params = new URLSearchParams({
    plate: needle,
    page: String(targetPage),
    page_size: "10",
  });
  try {
    const resp = await fetch(`/v1/admin/db/query/audit?${params.toString()}`, {
      headers: getApiHeaders(),
    });
    if (!resp.ok) return;
    const data = await resp.json();
    const meta = data.meta || {};
    dbAuditPageCursor = Number(meta.page || 1);
    if (dbAuditPageInfo) {
      dbAuditPageInfo.textContent =
        `Sayfa ${dbAuditPageCursor} / ${Math.max(1, Number(meta.total_pages || 1))} (Toplam: ${Number(meta.total_items || 0)})`;
    }
    if (dbAuditPagePrevBtn) dbAuditPagePrevBtn.disabled = !meta.has_prev;
    if (dbAuditPageNextBtn) dbAuditPageNextBtn.disabled = !meta.has_next;
    renderAuditRecords((data.records || []).slice().reverse());
  } catch (_err) {}
}

if (dbAuditPagePrevBtn) {
  dbAuditPagePrevBtn.addEventListener("click", () => {
    loadPaginatedAuditPage(Math.max(1, dbAuditPageCursor - 1));
  });
}
if (dbAuditPageNextBtn) {
  dbAuditPageNextBtn.addEventListener("click", () => {
    loadPaginatedAuditPage(dbAuditPageCursor + 1);
  });
}

function renderOccupancyDonutSvg(occ, cap) {
  if (!parkingOccupancyDonut) return;
  const safeCap = Math.max(1, Number(cap || 1));
  const safeOcc = Math.max(0, Number(occ || 0));
  const pct = Math.min(100, Math.round((safeOcc / safeCap) * 100));
  const radius = 36;
  const circumference = 2 * Math.PI * radius;
  const offset = circumference - (pct / 100) * circumference;
  const strokeColor = pct >= 90 ? "#ef4444" : pct >= 70 ? "#f59e0b" : "var(--accent, #2563eb)";
  parkingOccupancyDonut.innerHTML =
    `<svg class="occupancy-donut-svg" viewBox="0 0 92 92" role="img" aria-label="Doluluk %${pct}">`
    + `<circle cx="46" cy="46" r="${radius}" fill="none" stroke="var(--border, #cbd5e1)" stroke-width="10"/>`
    + `<circle cx="46" cy="46" r="${radius}" fill="none" stroke="${strokeColor}" stroke-width="10" `
    + `stroke-linecap="round" stroke-dasharray="${circumference.toFixed(2)}" `
    + `stroke-dashoffset="${offset.toFixed(2)}" transform="rotate(-90 46 46)">`
    + `<title>${escapeHtml(safeOcc)} / ${escapeHtml(safeCap)} araç (%${pct})</title></circle>`
    + `<text x="46" y="44" text-anchor="middle" font-size="16" font-weight="800" fill="currentColor">%${pct}</text>`
    + `<text x="46" y="58" text-anchor="middle" font-size="9" font-weight="600" fill="var(--muted, #64748b)">DOLU</text>`
    + `</svg>`;
}

function renderAnalyticsTrendSvg(hourlyEntries) {
  if (!analyticsSvgChart) return;
  if (!hourlyEntries || hourlyEntries.length === 0) {
    analyticsSvgChart.innerHTML = '<div class="meta">Saatlik SVG grafik verisi bekleniyor.</div>';
    return;
  }
  const width = 560;
  const height = 165;
  const padX = 28;
  const padTop = 20;
  const padBottom = 26;
  const plotW = width - padX * 2;
  const plotH = height - padTop - padBottom;
  const maxVal = Math.max(1, ...hourlyEntries.map(([, c]) => Number(c || 0)));
  const count = hourlyEntries.length;
  const stepX = plotW / Math.max(1, count);
  const barW = Math.min(34, Math.max(12, stepX * 0.54));

  const barsSvg = [];
  const linePoints = [];
  hourlyEntries.forEach(([label, rawCount], idx) => {
    const val = Number(rawCount || 0);
    const barH = Math.max(4, (val / maxVal) * plotH);
    const cx = padX + stepX * idx + stepX / 2;
    const x = cx - barW / 2;
    const y = padTop + plotH - barH;
    linePoints.push(`${cx.toFixed(1)},${y.toFixed(1)}`);
    barsSvg.push(
      `<g class="svg-bar-rect">`
      + `<rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${barW.toFixed(1)}" height="${barH.toFixed(1)}" `
      + `rx="4" fill="var(--accent, #2563eb)" opacity="0.88"><title>${escapeHtml(label)}: ${escapeHtml(val)} araç</title></rect>`
      + `<text x="${cx.toFixed(1)}" y="${Math.max(11, y - 4).toFixed(1)}" text-anchor="middle" font-size="9.5" font-weight="700" fill="currentColor">${escapeHtml(val)}</text>`
      + `<text x="${cx.toFixed(1)}" y="${height - 7}" text-anchor="middle" font-size="9" fill="var(--muted, #64748b)">${escapeHtml(String(label).slice(0, 5))}</text>`
      + `</g>`,
    );
  });

  const polyline = linePoints.length >= 2
    ? `<polyline fill="none" stroke="#10b981" stroke-width="2.2" points="${linePoints.join(" ")}"/>`
    : "";
  analyticsSvgChart.innerHTML =
    `<svg class="analytics-trend-svg" viewBox="0 0 ${width} ${height}" role="img" aria-label="Saatlik Yoğunluk SVG Grafiği">`
    + `<line x1="${padX}" y1="${padTop + plotH}" x2="${width - padX}" y2="${padTop + plotH}" stroke="var(--border-strong, #cbd5e1)" stroke-width="1"/>`
    + barsSvg.join("")
    + polyline
    + `</svg>`;
}

function renderParkingSlotGrid(activeSessions, capacity) {
  if (!parkingSlotGrid) return;
  const totalSlots = Math.min(24, Math.max(12, Number(capacity || 24)));
  const sessions = Array.isArray(activeSessions) ? activeSessions : [];
  const tiles = [];
  for (let i = 0; i < totalSlots; i += 1) {
    const slotCode = `A-${String(i + 1).padStart(2, "0")}`;
    const sess = sessions[i];
    const reserved = latestReservedSlotMap[slotCode];
    if (sess) {
      const safePlate = escapeHtml(sess.plate_text);
      const cls = sess.is_vip ? "parking-slot-tile vip" : "parking-slot-tile occupied";
      tiles.push(
        `<button type="button" class="${cls}" data-slot-plate="${safePlate}" title="${safePlate} profili">`
        + `<strong>${slotCode}</strong>`
        + `<span>${safePlate}</span>`
        + `</button>`,
      );
    } else if (reserved) {
      const resPlate = escapeHtml(reserved.plate_text);
      tiles.push(
        `<button type="button" class="parking-slot-tile reserved" data-slot-plate="${resPlate}" title="Rezerve: ${resPlate}">`
        + `<strong>${slotCode}</strong>`
        + `<span>${resPlate}</span>`
        + `</button>`,
      );
    } else {
      tiles.push(
        `<div class="parking-slot-tile">`
        + `<strong>${slotCode}</strong>`
        + `<span>Boş</span>`
        + `</div>`,
      );
    }
  }
  parkingSlotGrid.innerHTML = tiles.join("");
}

function refreshKioskView() {
  if (!kioskOverlay) return;
  if (kioskOccupancyBadge && kpiParkingOccupancy) {
    kioskOccupancyBadge.textContent = kpiParkingOccupancy.textContent || "0 / 500";
  }
  const latest = latestActiveSessionsCache.length > 0
    ? latestActiveSessionsCache[latestActiveSessionsCache.length - 1]
    : null;
  if (kioskPlateDisplay) {
    const fallbackPlate = platePrimaryText ? platePrimaryText.textContent : "";
    const text = latest ? latest.plate_text : (fallbackPlate && fallbackPlate !== "--" ? fallbackPlate : "-- --- ---");
    kioskPlateDisplay.textContent = text;
  }
  if (kioskLedBoard) {
    const line1 = ledBoardLine1 ? ledBoardLine1.textContent : "PLATE-VISION KAPISI";
    const line2 = ledBoardLine2 ? ledBoardLine2.textContent : "ARAÇ BEKLENİYOR";
    kioskLedBoard.textContent = `${line1} · ${line2}`;
  }
  if (kioskRecentList) {
    if (latestActiveSessionsCache.length === 0) {
      kioskRecentList.innerHTML = '<div class="meta">Henüz aktif araç yok.</div>';
    } else {
      kioskRecentList.innerHTML = latestActiveSessionsCache
        .slice()
        .reverse()
        .slice(0, 8)
        .map((s) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(s.plate_text)}</strong> (${escapeHtml(s.country_code || "TR")})</span>`
          + `<span class="badge">${s.is_vip ? "VIP" : "İçeride"}</span>`
          + `</div>`
        ))
        .join("");
    }
  }
}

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
    const heroGaugeArc = document.getElementById("heroGaugeArc");
    const heroGaugePct = document.getElementById("heroGaugePct");
    const heroGaugeDetail = document.getElementById("heroGaugeDetail");
    const kpiOccupancyBarFill = document.getElementById("kpiOccupancyBarFill");
    if (heroGaugeArc) {
      heroGaugeArc.style.strokeDashoffset = (176 * (1 - pct / 100)).toFixed(1);
      heroGaugeArc.style.stroke = pct >= 90 ? "#f87171" : (pct >= 70 ? "#fbbf24" : "#38bdf8");
    }
    if (heroGaugePct) heroGaugePct.textContent = `${pct}%`;
    if (heroGaugeDetail) heroGaugeDetail.textContent = `${occ} / ${cap} dolu`;
    if (kpiOccupancyBarFill) kpiOccupancyBarFill.style.width = `${pct}%`;
    if (parkingOccupancyLabel) parkingOccupancyLabel.textContent = `${occ} / ${cap} İçeride (${pct}%)`;
    if (parkingOccupancyFill) parkingOccupancyFill.style.width = `${pct}%`;
    renderOccupancyDonutSvg(occ, cap);
    if (parkingRevenueTotal) parkingRevenueTotal.textContent = `${rev} TRY`;

    const active = data.active_sessions || [];
    latestActiveSessionsCache = active;
    renderParkingSlotGrid(active, cap);
    if (kioskOverlay && !kioskOverlay.classList.contains("hidden")) {
      refreshKioskView();
    }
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
            const sid = escapeHtml(s.session_id || "");
            return (
              `<div class="audit-item">`
              + `<span><strong>${safePlate}</strong> &middot; ${mins} dk</span>`
              + `<div class="movement-actions">`
              + `<span class="badge">${fee} ${curr}</span>`
              + `<button type="button" class="mini-action-btn" data-rec-id="${sid}" data-rec-plate="${safePlate}" data-rec-mins="${mins}" data-rec-fee="${fee}" data-rec-curr="${curr}">Fiş Yazdır</button>`
              + `</div></div>`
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
      zone_id: parkingZoneSelect ? (parkingZoneSelect.value || "MAIN") : "MAIN",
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
  await loadParkingZones();
  await loadParkingReservations();
  await loadRecentTickets();
  await loadGateBridgeStatus();
  if (isAdminUser()) {
    await loadParkingAnalytics();
  }
}

async function loadParkingTariff() {
  if (!tariffStatusMsg) return;
  try {
    const resp = await fetch("/v1/parking/tariff", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const t = await resp.json();
    if (tariffGraceInput) tariffGraceInput.value = String(t.grace_period_minutes ?? 15);
    if (tariffHourlyInput) tariffHourlyInput.value = String(t.hourly_rate ?? 50);
    if (tariffDailyMaxInput) tariffDailyMaxInput.value = String(t.daily_max_rate ?? 400);
    if (tariffVipFreeCheck) tariffVipFreeCheck.checked = Boolean(t.vip_free_parking);
    tariffStatusMsg.textContent =
      `Aktif Tarife: ${t.grace_period_minutes} dk ücretsiz, `
      + `${t.hourly_rate} ${t.currency}/saat, tavan ${t.daily_max_rate} ${t.currency}`;
  } catch (_err) {}
}

async function loadParkingAnalytics() {
  if (!isAdminUser() || !analyticsSummaryStrip || !analyticsChartBars) return;
  try {
    const resp = await fetch("/v1/parking/analytics", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const rep = await resp.json();
    analyticsSummaryStrip.textContent =
      `Giriş: ${rep.total_entries} | Çıkış: ${rep.total_exits} `
      + `| Ortalama Süre: ${rep.average_duration_minutes} dk `
      + `| Gelir: ${Number(rep.total_revenue || 0).toFixed(2)} ${rep.currency}`;
    const hourly = Object.entries(rep.hourly_entries || {});
    renderAnalyticsTrendSvg(hourly);
    if (hourly.length === 0) {
      analyticsChartBars.innerHTML = '<div class="meta">Henüz saatlik hareket verisi yok.</div>';
      return;
    }
    const maxCount = Math.max(1, ...hourly.map(([, cnt]) => Number(cnt || 0)));
    analyticsChartBars.innerHTML = hourly
      .map(([hourLabel, count]) => {
        const val = Number(count || 0);
        const pct = Math.max(4, Math.round((val / maxCount) * 100));
        return (
          `<div class="analytics-bar-row">`
          + `<span>${escapeHtml(hourLabel)}</span>`
          + `<div class="analytics-bar-track"><div class="analytics-bar-fill" style="width:${pct}%"></div></div>`
          + `<strong>${escapeHtml(val)} araç</strong>`
          + `</div>`
        );
      })
      .join("");
  } catch (_err) {}
}

if (saveTariffBtn) {
  saveTariffBtn.addEventListener("click", async () => {
    const payload = {
      grace_period_minutes: Math.max(0, Number(tariffGraceInput ? tariffGraceInput.value : 15)),
      hourly_rate: Math.max(0, Number(tariffHourlyInput ? tariffHourlyInput.value : 50)),
      daily_max_rate: Math.max(0, Number(tariffDailyMaxInput ? tariffDailyMaxInput.value : 400)),
      vip_free_parking: tariffVipFreeCheck ? Boolean(tariffVipFreeCheck.checked) : true,
      currency: "TRY",
    };
    const resp = await fetch("/v1/parking/tariff", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify(payload),
    });
    const data = await resp.json();
    if (tariffStatusMsg) {
      tariffStatusMsg.textContent = resp.ok
        ? `Tarife güncellendi: ${data.hourly_rate} ${data.currency}/saat (tavan ${data.daily_max_rate})`
        : `Hata: ${data.message || resp.status}`;
    }
  });
}

if (refreshAnalyticsBtn) {
  refreshAnalyticsBtn.addEventListener("click", loadParkingAnalytics);
}

if (downloadParkingCsvBtn) {
  downloadParkingCsvBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/parking/report.csv", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const csvText = await resp.text();
    const blob = new Blob([csvText], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "parking_report.csv";
    a.click();
    URL.revokeObjectURL(url);
  });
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
    if (isAdminUser()) {
      loadServiceInfo();
      loadWatchlist();
      loadAuditSummary();
      loadRecentAudit();
      loadActiveLearningQueue();
      loadRuntimeTelemetry();
    }
    loadParkingStatus();
  });
}

function lockAuthOverlay(errMsg) {
  currentAuthUser = null;
  document.querySelectorAll('[data-role-only="admin"]').forEach((el) => {
    el.classList.add("role-hidden");
  });
  updateSidebarGroupCounts();
  renderSidebarPins();
  if (appShell) appShell.classList.add("auth-locked");
  if (authLoginOverlay) authLoginOverlay.classList.remove("hidden");
  if (logoutBtn) logoutBtn.classList.add("hidden");
  if (changeMyPwdBtn) changeMyPwdBtn.classList.add("hidden");
  if (userRoleBadge) userRoleBadge.classList.add("hidden");
  if (operatorAvatar) operatorAvatar.textContent = "??";
  if (operatorNameLabel) operatorNameLabel.textContent = "Oturum Bekleniyor";
  if (loginErrorBanner) {
    if (errMsg) {
      loginErrorBanner.textContent = errMsg;
      loginErrorBanner.classList.remove("hidden");
    } else {
      loginErrorBanner.textContent = "";
      loginErrorBanner.classList.add("hidden");
    }
  }
}

function applyAuthenticatedUser(user) {
  currentAuthUser = user;
  const adminFlag = user && user.role === "admin";
  document.querySelectorAll('[data-role-only="admin"]').forEach((el) => {
    el.classList.toggle("role-hidden", !adminFlag);
  });
  updateSidebarGroupCounts();
  renderSidebarPins();
  if (loginErrorBanner) {
    loginErrorBanner.textContent = "";
    loginErrorBanner.classList.add("hidden");
  }
  if (operatorAvatar) operatorAvatar.textContent = adminFlag ? "AD" : "OP";
  if (operatorNameLabel) {
    operatorNameLabel.textContent = user.display_name || user.username || "Kullanıcı";
  }
  if (userRoleBadge) {
    userRoleBadge.textContent = adminFlag ? "Yönetici (Admin)" : "Operatör";
    userRoleBadge.className = `user-role-chip ${adminFlag ? "user-role-admin" : "user-role-operator"}`;
  }
  if (logoutBtn) logoutBtn.classList.remove("hidden");
  if (changeMyPwdBtn) changeMyPwdBtn.classList.remove("hidden");
  if (authLoginOverlay) authLoginOverlay.classList.add("hidden");
  if (appShell) appShell.classList.remove("auth-locked");

  checkReadiness();
  loadParkingStatus();
  loadSitesList();
  startRealtimeEventStream();
  if (adminFlag) {
    switchWorkspaceView("dashboard", "scannerView", null, "Otopark Yönetim Paneli");
    loadServiceInfo();
    loadWatchlist();
    loadAuditSummary();
    loadRecentAudit();
    loadActiveLearningQueue();
    loadRuntimeTelemetry();
    loadUsersList();
    loadParkingTariff();
    loadParkingAnalytics();
  } else {
    switchWorkspaceView("image", "scannerView", "imageTab", "Görsel Plaka Tarama");
  }
}

async function bootstrapAuthSession() {
  let savedToken = "";
  try {
    savedToken = window.sessionStorage ? (window.sessionStorage.getItem("pv_auth_token") || "") : "";
  } catch (_err) {}
  if (!savedToken) {
    lockAuthOverlay("");
    return;
  }
  try {
    const resp = await fetch("/v1/auth/me", { headers: getApiHeaders() });
    if (!resp.ok) {
      try {
        window.sessionStorage.removeItem("pv_auth_token");
      } catch (_err) {}
      lockAuthOverlay("");
      return;
    }
    const user = await resp.json();
    applyAuthenticatedUser(user);
  } catch (_err) {
    lockAuthOverlay("");
  }
}

const toggleLoginPwdBtn = document.getElementById("toggleLoginPwdBtn");
if (toggleLoginPwdBtn && loginPassword) {
  toggleLoginPwdBtn.addEventListener("click", () => {
    const isHidden = loginPassword.type === "password";
    loginPassword.type = isHidden ? "text" : "password";
    toggleLoginPwdBtn.textContent = isHidden ? "Gizle" : "Göster";
  });
}

if (fillAdminDemoBtn) {
  fillAdminDemoBtn.addEventListener("click", () => {
    if (loginUsername) loginUsername.value = "admin";
    if (loginPassword) loginPassword.value = "admin123";
  });
}

if (fillOperatorDemoBtn) {
  fillOperatorDemoBtn.addEventListener("click", () => {
    if (loginUsername) loginUsername.value = "operator";
    if (loginPassword) loginPassword.value = "operator123";
  });
}

if (loginForm) {
  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const username = (loginUsername ? loginUsername.value : "").trim();
    const password = loginPassword ? loginPassword.value : "";
    if (!username || !password) {
      lockAuthOverlay("Lütfen kullanıcı adı ve şifre girin.");
      return;
    }
    try {
      const resp = await fetch("/v1/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        const msg = resp.status === 401
          ? "Geçersiz kullanıcı adı veya şifre."
          : (data.message || "Giriş başarısız.");
        lockAuthOverlay(msg);
        return;
      }
      try {
        if (window.sessionStorage) {
          window.sessionStorage.setItem("pv_auth_token", data.token);
        }
      } catch (_err) {}
      applyAuthenticatedUser(data.user);
    } catch (_err) {
      lockAuthOverlay("Sunucuya bağlanılamadı.");
    }
  });
}

if (logoutBtn) {
  logoutBtn.addEventListener("click", async () => {
    try {
      await fetch("/v1/auth/logout", {
        method: "POST",
        headers: getApiHeaders(),
      });
    } catch (_err) {}
    try {
      if (window.sessionStorage) {
        window.sessionStorage.removeItem("pv_auth_token");
      }
    } catch (_err) {}
    stopLiveVideoPlayback();
    stopAutoScan();
    stopRealtimeEventStream();
    lockAuthOverlay("");
  });
}

async function loadUsersList() {
  if (!isAdminUser() || !usersList) return;
  try {
    const resp = await fetch("/v1/auth/users", { headers: getApiHeaders() });
    if (!resp.ok) {
      usersList.textContent = "Kullanıcı listesi alınamadı.";
      return;
    }
    const data = await resp.json();
    const users = data.users || [];
    if (users.length === 0) {
      usersList.textContent = "Kayıtlı kullanıcı yok.";
      return;
    }
    usersList.innerHTML = users
      .map((u) => {
        const safeUser = escapeHtml(u.username);
        const safeName = escapeHtml(u.display_name || u.username);
        const safeRole = escapeHtml(u.role);
        const activeText = u.is_active ? "Aktif" : "Pasif";
        const toggleText = u.is_active ? "Pasife Al" : "Aktif Et";
        const nextFlag = u.is_active ? "false" : "true";
        const roleCls = u.role === "admin" ? "cat-vip" : "cat-allowlist";
        return (
          `<div class="audit-item">`
          + `<span><strong>${safeUser}</strong> (${safeName})`
          + `<span class="cat-pill ${roleCls}">${safeRole}</span>`
          + ` &middot; ${activeText}</span>`
          + `<div class="movement-actions">`
          + `<button type="button" class="mini-action-btn" data-toggle-user="${safeUser}" data-next-active="${nextFlag}">${toggleText}</button>`
          + `<button type="button" class="mini-action-btn" data-unlock-user="${safeUser}">Kilidi Aç</button>`
          + `<button type="button" class="mini-action-btn" data-delete-user="${safeUser}">Sil</button>`
          + `</div></div>`
        );
      })
      .join("");
  } catch (_err) {
    usersList.textContent = "Kullanıcılar yüklenirken hata oluştu.";
  }
  await loadAuthAuditLogs();
}

async function loadAuthAuditLogs() {
  if (!isAdminUser() || !authAuditLogsList) return;
  try {
    const resp = await fetch("/v1/auth/audit?limit=30", { headers: getApiHeaders() });
    if (!resp.ok) {
      authAuditLogsList.textContent = "Auth denetim kayıtları alınamadı.";
      return;
    }
    const data = await resp.json();
    const events = data.events || [];
    if (events.length === 0) {
      authAuditLogsList.textContent = "Henüz kimlik doğrulama kaydı yok.";
      return;
    }
    authAuditLogsList.innerHTML = events
      .map((ev) => {
        const badgeCls = ev.success ? "cat-allowlist" : "cat-denylist";
        const tsText = ev.timestamp_epoch_ms
          ? new Date(ev.timestamp_epoch_ms).toLocaleTimeString("tr-TR")
          : "";
        return (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(ev.username || "-")}</strong>`
          + ` <span class="cat-pill ${badgeCls}">${escapeHtml(ev.event_type)}</span>`
          + ` · ${escapeHtml(ev.detail || "")}</span>`
          + `<span class="meta">${escapeHtml(tsText)}</span>`
          + `</div>`
        );
      })
      .join("");
  } catch (_err) {
    authAuditLogsList.textContent = "Auth kayıtları yüklenirken hata oluştu.";
  }
}

if (refreshUsersBtn) {
  refreshUsersBtn.addEventListener("click", loadUsersList);
}
if (refreshAuthAuditBtn) {
  refreshAuthAuditBtn.addEventListener("click", loadAuthAuditLogs);
}

if (createUserBtn) {
  createUserBtn.addEventListener("click", async () => {
    const username = (newUserUsername ? newUserUsername.value : "").trim();
    const displayName = (newUserDisplayName ? newUserDisplayName.value : "").trim();
    const password = newUserPassword ? newUserPassword.value : "";
    const role = newUserRole ? newUserRole.value : "operator";
    if (username.length < 2 || password.length < 4) {
      if (userMgmtMsg) {
        userMgmtMsg.textContent = "Kullanıcı adı en az 2, şifre en az 4 karakter olmalıdır.";
      }
      return;
    }
    const resp = await fetch("/v1/auth/users", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        username,
        password,
        role,
        display_name: displayName,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      if (userMgmtMsg) userMgmtMsg.textContent = `Hata: ${data.message || resp.status}`;
      return;
    }
    if (newUserUsername) newUserUsername.value = "";
    if (newUserDisplayName) newUserDisplayName.value = "";
    if (newUserPassword) newUserPassword.value = "";
    if (userMgmtMsg) userMgmtMsg.textContent = `Kullanıcı eklendi: ${data.username} (${data.role})`;
    await loadUsersList();
  });
}

if (usersList) {
  usersList.addEventListener("click", async (event) => {
    const toggleBtn = event.target.closest("[data-toggle-user]");
    if (toggleBtn) {
      const targetUser = toggleBtn.dataset.toggleUser || "";
      const nextActive = toggleBtn.dataset.nextActive === "true";
      const resp = await fetch(`/v1/auth/users/${encodeURIComponent(targetUser)}/status`, {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ is_active: nextActive }),
      });
      const data = await resp.json();
      if (userMgmtMsg) {
        userMgmtMsg.textContent = resp.ok
          ? `${data.username} durumu güncellendi: ${data.is_active ? "Aktif" : "Pasif"}`
          : `Hata: ${data.message || resp.status}`;
      }
      await loadUsersList();
      return;
    }
    const unlockBtn = event.target.closest("[data-unlock-user]");
    if (unlockBtn) {
      const targetUser = unlockBtn.dataset.unlockUser || "";
      const resp = await fetch(`/v1/auth/users/${encodeURIComponent(targetUser)}/unlock`, {
        method: "POST",
        headers: getApiHeaders(),
      });
      const data = await resp.json();
      if (userMgmtMsg) {
        userMgmtMsg.textContent = resp.ok
          ? `${data.username} kilidi kaldırıldı.`
          : `Hata: ${data.message || resp.status}`;
      }
      await loadUsersList();
      return;
    }
    const deleteBtn = event.target.closest("[data-delete-user]");
    if (deleteBtn) {
      const targetUser = deleteBtn.dataset.deleteUser || "";
      const resp = await fetch(`/v1/auth/users/${encodeURIComponent(targetUser)}`, {
        method: "DELETE",
        headers: getApiHeaders(),
      });
      const data = await resp.json();
      if (userMgmtMsg) {
        userMgmtMsg.textContent = resp.ok
          ? `${data.username} silindi.`
          : `Hata: ${data.message || resp.status}`;
      }
      await loadUsersList();
    }
  });
}

async function loadActiveSiteSummary(siteIdOverride) {
  if (!siteSummaryPanel) return;
  const selectedId =
    siteIdOverride || (activeSiteSelect && activeSiteSelect.value) || "default";
  try {
    const resp = await fetch(
      `/v1/sites/${encodeURIComponent(selectedId)}/summary`,
      { headers: getApiHeaders() },
    );
    if (!resp.ok) {
      siteSummaryPanel.textContent = "Şube özeti yüklenemedi.";
      return;
    }
    const summary = await resp.json();
    const s = summary.site || {};
    siteSummaryPanel.textContent =
      `Aktif Şube: ${s.name || selectedId} (${s.site_id || selectedId}) · `
      + `Kapasite: ${s.capacity || 0} · Giriş: ${summary.total_entries || 0} · `
      + `Çıkış: ${summary.total_exits || 0} · Gelir: ${Number(summary.total_revenue || 0).toFixed(2)} ${s.currency || "TRY"}`;
  } catch (_err) {
    siteSummaryPanel.textContent = "Şube özeti alınırken hata oluştu.";
  }
}

async function loadSitesList() {
  try {
    const resp = await fetch("/v1/sites", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const sites = data.sites || [];
    if (activeSiteSelect) {
      let current = activeSiteSelect.value || "default";
      try {
        const saved = window.sessionStorage && window.sessionStorage.getItem("pv_active_site_id");
        if (saved) current = saved;
      } catch (_err) {}
      activeSiteSelect.innerHTML = sites
        .map((s) => `<option value="${escapeHtml(s.site_id)}">${escapeHtml(s.name)} (${escapeHtml(s.site_id)})</option>`)
        .join("");
      if (sites.some((s) => s.site_id === current)) {
        activeSiteSelect.value = current;
      }
    }
    if (sitesList && isAdminUser()) {
      sitesList.innerHTML = sites.length === 0
        ? "Kayıtlı şube yok."
        : sites
          .map((s) => {
            const safeId = escapeHtml(s.site_id);
            const delBtn = s.site_id === "default"
              ? '<span class="badge">Varsayılan</span>'
              : `<button type="button" class="mini-action-btn" data-delete-site="${safeId}">Sil</button>`;
            return (
              `<div class="audit-item">`
              + `<span><strong>${escapeHtml(s.name)}</strong> (${safeId}) · Kapasite: ${s.capacity} · ${escapeHtml(s.address || "-")}</span>`
              + `<div class="movement-actions">`
              + `<button type="button" class="mini-action-btn" data-select-site="${safeId}">Seç</button>`
              + delBtn
              + `</div></div>`
            );
          })
          .join("");
    }
    await loadActiveSiteSummary();
  } catch (_err) {}
}

if (activeSiteSelect) {
  activeSiteSelect.addEventListener("change", async () => {
    try {
      if (window.sessionStorage) {
        window.sessionStorage.setItem("pv_active_site_id", activeSiteSelect.value || "default");
      }
    } catch (_err) {}
    await loadActiveSiteSummary(activeSiteSelect.value);
  });
}

if (refreshSitesBtn) {
  refreshSitesBtn.addEventListener("click", loadSitesList);
}

if (createSiteBtn) {
  createSiteBtn.addEventListener("click", async () => {
    const siteId = (newSiteIdInput ? newSiteIdInput.value : "").trim();
    const name = (newSiteNameInput ? newSiteNameInput.value : "").trim();
    const address = (newSiteAddressInput ? newSiteAddressInput.value : "").trim();
    const capacity = Number(newSiteCapacityInput ? newSiteCapacityInput.value : 100) || 100;
    const resp = await fetch("/v1/sites", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ site_id: siteId, name, address, capacity }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      if (siteSummaryPanel) siteSummaryPanel.textContent = `Hata: ${data.message || resp.status}`;
      return;
    }
    if (newSiteIdInput) newSiteIdInput.value = "";
    if (newSiteNameInput) newSiteNameInput.value = "";
    if (newSiteAddressInput) newSiteAddressInput.value = "";
    await loadSitesList();
  });
}

if (sitesList) {
  sitesList.addEventListener("click", async (event) => {
    const selectBtn = event.target.closest("[data-select-site]");
    if (selectBtn && activeSiteSelect) {
      const targetSite = selectBtn.dataset.selectSite || "default";
      activeSiteSelect.value = targetSite;
      try {
        if (window.sessionStorage) {
          window.sessionStorage.setItem("pv_active_site_id", targetSite);
        }
      } catch (_err) {}
      await loadActiveSiteSummary(targetSite);
      return;
    }
    const deleteBtn = event.target.closest("[data-delete-site]");
    if (deleteBtn) {
      const targetSite = deleteBtn.dataset.deleteSite || "";
      const resp = await fetch(`/v1/sites/${encodeURIComponent(targetSite)}`, {
        method: "DELETE",
        headers: getApiHeaders(),
      });
      if (!resp.ok && siteSummaryPanel) {
        const data = await resp.json();
        siteSummaryPanel.textContent = `Hata: ${data.message || resp.status}`;
      }
      await loadSitesList();
    }
  });
}

async function loadCamerasList() {
  if (!camerasGrid) return;
  try {
    const resp = await fetch("/v1/cameras", { headers: getApiHeaders() });
    if (!resp.ok) {
      camerasGrid.textContent = "Kameralar yüklenemedi.";
      return;
    }
    const data = await resp.json();
    const cams = data.cameras || [];
    if (cams.length === 0) {
      camerasGrid.innerHTML = '<div class="meta">Henüz kayıtlı kamera yok.</div>';
      await loadCameraWall();
      return;
    }
    camerasGrid.innerHTML = cams
      .map((cam) => {
        const safeId = escapeHtml(cam.camera_id);
        const safeName = escapeHtml(cam.name);
        const safeUrl = escapeHtml(cam.stream_url);
        const safeDir = escapeHtml(cam.gate_direction);
        const safeCountry = escapeHtml(cam.country_code || "TR");
        const autoLabel = cam.auto_barrier ? "Otomatik Bariyer Açık" : "Sadece İzleme";
        return (
          `<div class="camera-tile">`
          + `<div class="camera-tile-head">`
          + `<strong>${safeName} (${safeId})</strong>`
          + `<span class="badge">${safeDir} &middot; ${safeCountry}</span>`
          + `</div>`
          + `<div class="camera-tile-url">${safeUrl}</div>`
          + `<div class="meta">${escapeHtml(autoLabel)}</div>`
          + `<div class="controls-row" style="margin: 0;">`
          + `<input type="text" data-cam-plate="${safeId}" placeholder="Plaka simüle et (34ABC123)" style="flex: 1;">`
          + `<button type="button" class="primary" data-trigger-cam="${safeId}">Tetikle</button>`
          + `<button type="button" class="danger" data-remove-cam="${safeId}">Sil</button>`
          + `</div>`
          + `<div class="controls-row" style="margin: 6px 0 0;">`
          + `<input type="file" accept="image/png,image/jpeg,image/webp" data-cam-file="${safeId}" style="flex: 1;">`
          + `<button type="button" class="secondary" data-scan-cam="${safeId}">Kare Tara</button>`
          + `</div>`
          + `<div class="meta" data-cam-scan-out="${safeId}"></div>`
          + `</div>`
        );
      })
      .join("");
  } catch (_err) {
    camerasGrid.textContent = "Kamera listesi alınamadı.";
  }
}

if (refreshCamerasBtn) {
  refreshCamerasBtn.addEventListener("click", loadCamerasList);
}

if (addCameraBtn) {
  addCameraBtn.addEventListener("click", async () => {
    const cameraId = (camIdInput ? camIdInput.value : "").trim();
    const name = (camNameInput ? camNameInput.value : "").trim();
    const streamUrl = (camUrlInput ? camUrlInput.value : "").trim();
    const gateDirection = camDirectionSelect ? camDirectionSelect.value : "entry";
    const autoBarrier = camAutoBarrierCheck ? Boolean(camAutoBarrierCheck.checked) : true;
    const country = countrySelect ? (countrySelect.value || "TR") : "TR";
    if (!cameraId || !name || !streamUrl) {
      if (cameraDispatchMsg) {
        cameraDispatchMsg.textContent = "Kamera ID, ad ve akış URL alanlarını doldurun.";
      }
      return;
    }
    const resp = await fetch("/v1/cameras", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        camera_id: cameraId,
        name,
        stream_url: streamUrl,
        gate_direction: gateDirection,
        auto_barrier: autoBarrier,
        country_code: country,
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      if (cameraDispatchMsg) cameraDispatchMsg.textContent = `Hata: ${data.message || resp.status}`;
      return;
    }
    if (camIdInput) camIdInput.value = "";
    if (camNameInput) camNameInput.value = "";
    if (camUrlInput) camUrlInput.value = "";
    if (cameraDispatchMsg) cameraDispatchMsg.textContent = `Kamera eklendi: ${data.name}`;
    await loadCamerasList();
  });
}

async function loadCameraHistory() {
  if (!cameraHistoryList) return;
  try {
    const resp = await fetch("/v1/cameras/history?limit=15", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const evs = data.events || [];
    if (evs.length === 0) {
      cameraHistoryList.textContent = "Henüz kamera geçişi yok.";
      return;
    }
    cameraHistoryList.innerHTML = evs
      .map((ev) => {
        const cls = ev.barrier_action === "opened" ? "cat-allowlist" : "cat-stolen";
        return (
          `<div class="audit-item">`
          + `<span><strong>[${escapeHtml(ev.camera_name)}] ${escapeHtml(ev.plate_text)}</strong> `
          + `<span class="cat-pill ${cls}">${escapeHtml(ev.barrier_action)}</span></span>`
          + `<span class="badge">${escapeHtml(ev.gate_direction)}</span>`
          + `</div>`
        );
      })
      .join("");
  } catch (_err) {}
}

if (refreshCamHistoryBtn) refreshCamHistoryBtn.addEventListener("click", loadCameraHistory);

if (camerasGrid) {
  camerasGrid.addEventListener("click", async (event) => {
    const scanBtn = event.target.closest("[data-scan-cam]");
    if (scanBtn) {
      const camId = scanBtn.dataset.scanCam || "";
      const fileEl = camerasGrid.querySelector(`[data-cam-file="${CSS.escape(camId)}"]`);
      const outEl = camerasGrid.querySelector(`[data-cam-scan-out="${CSS.escape(camId)}"]`);
      const file = fileEl && fileEl.files ? fileEl.files[0] : null;
      if (!file) {
        if (outEl) outEl.textContent = "Önce bir kare görseli seçin.";
        return;
      }
      if (outEl) outEl.textContent = "Taranıyor...";
      const payload = await readFileAsBase64Payload(file);
      const resp = await fetch(`/v1/cameras/${encodeURIComponent(camId)}/scan-frame`, {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({
          image_base64: payload.image_base64,
          mime_type: payload.mime_type,
          timestamp_ms: Date.now(),
        }),
      });
      const data = await resp.json();
      if (!resp.ok) {
        if (outEl) outEl.textContent = `Hata: ${data.message || resp.status}`;
        return;
      }
      const platesTxt = (data.plates || []).map((p) => p.plate_text).join(", ") || "Plaka yok";
      const actTxt = data.dispatch ? ` | Bariyer: ${data.dispatch.barrier_action}` : "";
      if (outEl) outEl.textContent = `${platesTxt}${actTxt} (${Number(data.latency_ms || 0).toFixed(1)} ms)`;
      await loadCameraHistory();
      await loadParkingStatus();
      return;
    }
    const triggerBtn = event.target.closest("[data-trigger-cam]");
    if (triggerBtn) {
      const camId = triggerBtn.dataset.triggerCam || "";
      const inputEl = camerasGrid.querySelector(`[data-cam-plate="${CSS.escape(camId)}"]`);
      const plateText = (inputEl ? inputEl.value : "").trim();
      if (plateText.length < 2) {
        if (cameraDispatchMsg) cameraDispatchMsg.textContent = "Lütfen test için plaka girin.";
        return;
      }
      const resp = await fetch(`/v1/cameras/${encodeURIComponent(camId)}/trigger`, {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ plate_text: plateText, timestamp_ms: Date.now() }),
      });
      const data = await resp.json();
      if (cameraDispatchMsg) {
        cameraDispatchMsg.textContent = resp.ok
          ? `[${data.camera_name}] ${data.plate_text} -> Bariyer: ${data.barrier_action}`
          : `Hata: ${data.message || resp.status}`;
      }
      await loadParkingStatus();
      await loadCameraHistory();
      return;
    }
    const removeBtn = event.target.closest("[data-remove-cam]");
    if (removeBtn) {
      const camId = removeBtn.dataset.removeCam || "";
      await fetch(`/v1/cameras/${encodeURIComponent(camId)}`, {
        method: "DELETE",
        headers: getApiHeaders(),
      });
      await loadCamerasList();
    }
  });
}

if (sidebarCollapseBtn) {
  sidebarCollapseBtn.addEventListener("click", () => {
    applySidebarCollapsedPreference(!document.body.classList.contains("sidebar-collapsed"));
  });
}

if (quickSettingsBtn && quickSettingsPopover) {
  quickSettingsBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    const isHidden = quickSettingsPopover.classList.toggle("hidden");
    quickSettingsBtn.setAttribute("aria-expanded", String(!isHidden));
  });
  document.addEventListener("click", (event) => {
    if (
      !quickSettingsPopover.classList.contains("hidden")
      && !quickSettingsPopover.contains(event.target)
      && event.target !== quickSettingsBtn
    ) {
      quickSettingsPopover.classList.add("hidden");
      quickSettingsBtn.setAttribute("aria-expanded", "false");
    }
  });
}

if (themeToggleBtn) {
  themeToggleBtn.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyThemePreference(next);
  });
}

if (highContrastBtn) {
  highContrastBtn.addEventListener("click", () => {
    const next = document.documentElement.dataset.theme === "high-contrast" ? "light" : "high-contrast";
    applyThemePreference(next);
  });
}

accentPickButtons.forEach((btn) => {
  btn.addEventListener("click", () => {
    applyAccentPreference(btn.dataset.accentPick || "blue");
  });
});

if (soundToggleBtn) {
  soundToggleBtn.addEventListener("click", () => {
    applySoundPreference(!soundAlertsEnabled);
  });
}

async function loadCorridorSummary() {
  if (!corridorSummaryStrip) return;
  try {
    const resp = await fetch("/v1/corridor/summary", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const s = await resp.json();
    corridorSummaryStrip.textContent =
      `Geçiş: ${s.total_passages} | İhlal: ${s.violation_count} `
      + `| Ort. Hız: ${Number(s.mean_speed_kmh || 0).toFixed(1)} km/s `
      + `| Gelir: ${(Number(s.total_toll_revenue || 0) + Number(s.total_fine_revenue || 0)).toFixed(2)} ${s.currency}`;
  } catch (_err) {}
}

async function submitCorridorEvent(direction) {
  const plateText = (corridorPlateInput ? corridorPlateInput.value : "").trim();
  const checkpointId = (corridorCheckpointInput ? corridorCheckpointInput.value : "").trim() || "CP_01";
  if (plateText.length < 2) {
    if (corridorResultMsg) corridorResultMsg.textContent = "Lütfen en az 2 karakterli bir plaka girin.";
    return;
  }
  const endpoint = direction === "exit" ? "/v1/corridor/exit" : "/v1/corridor/entry";
  const resp = await fetch(endpoint, {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      plate_text: plateText,
      country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
      checkpoint_id: checkpointId,
      timestamp_ms: Date.now(),
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    if (corridorResultMsg) corridorResultMsg.textContent = `Hata: ${data.message || resp.status}`;
    return;
  }
  if (corridorResultMsg) {
    corridorResultMsg.textContent = direction === "exit"
      ? `${data.plate_text}: ${Number(data.average_speed_kmh || 0).toFixed(1)} km/s`
        + `${data.is_speed_violation ? " [HIZ İHLALİ!]" : " [Normal]"} (${data.total_charge} ${data.currency})`
      : `${data.plate_text} koridora giriş yaptı (${data.entry_checkpoint_id}).`;
  }
  if (direction === "exit" && data.is_speed_violation) {
    showToast("Hız Koridoru İhlali", `${data.plate_text}: ${data.average_speed_kmh} km/s`, "warn");
  }
  await loadCorridorSummary();
}

if (corridorEntryBtn) corridorEntryBtn.addEventListener("click", () => submitCorridorEvent("entry"));
if (corridorExitBtn) corridorExitBtn.addEventListener("click", () => submitCorridorEvent("exit"));
if (refreshCorridorBtn) refreshCorridorBtn.addEventListener("click", loadCorridorSummary);

async function loadFleetSummary() {
  if (!fleetSummaryStrip) return;
  try {
    const resp = await fetch("/v1/fleet/summary", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const s = await resp.json();
    fleetSummaryStrip.textContent =
      `Aktif: ${s.active_vehicles} | Tamamlanan: ${s.completed_visits} `
      + `| SLA İhlal: ${s.sla_breach_count} `
      + `| Ort. Turnaround: ${Number(s.mean_turnaround_minutes || 0).toFixed(1)} dk`;
  } catch (_err) {}
}

async function submitFleetAction(action) {
  const plateText = (fleetPlateInput ? fleetPlateInput.value : "").trim();
  const carrierName = (fleetCarrierInput ? fleetCarrierInput.value : "").trim() || "LOJISTIK_01";
  const assignedZone = fleetZoneSelect ? fleetZoneSelect.value : "loading_dock";
  const countryCode = countrySelect ? (countrySelect.value || "TR") : "TR";
  if (plateText.length < 2) {
    if (fleetResultMsg) fleetResultMsg.textContent = "Lütfen en az 2 karakterli bir plaka girin.";
    return;
  }
  const isOut = action === "check-out";
  const endpoint = isOut ? "/v1/fleet/check-out" : "/v1/fleet/check-in";
  const body = isOut
    ? { plate_text: plateText, country_code: countryCode, timestamp_ms: Date.now() }
    : {
        plate_text: plateText,
        country_code: countryCode,
        carrier_name: carrierName,
        assigned_zone: assignedZone,
        timestamp_ms: Date.now(),
      };
  const resp = await fetch(endpoint, {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify(body),
  });
  const data = await resp.json();
  if (!resp.ok) {
    const errText = `Hata: ${data.message || resp.status}`;
    if (fleetResultMsg) fleetResultMsg.textContent = errText;
    showToast("Filo İşlemi Hatası", errText, "warn");
    return;
  }
  const msg = isOut
    ? `${data.plate_text} çıkış yaptı (${Number(data.turnaround_minutes || 0).toFixed(1)} dk)`
      + `${data.sla_breached ? ` [SLA AŞIMI: ${data.demurrage_fee} ${data.currency}]` : " [SLA Uygun]"}`
    : `${data.plate_text} terminale giriş yaptı (${data.carrier_name} / ${data.assigned_zone})`;
  if (fleetResultMsg) fleetResultMsg.textContent = msg;
  showToast("Filo Operasyonu", msg, isOut && data.sla_breached ? "warn" : "ok");
  await loadFleetSummary();
}

if (fleetCheckInBtn) fleetCheckInBtn.addEventListener("click", () => submitFleetAction("check-in"));
if (fleetCheckOutBtn) fleetCheckOutBtn.addEventListener("click", () => submitFleetAction("check-out"));
if (refreshFleetBtn) refreshFleetBtn.addEventListener("click", loadFleetSummary);

async function loadLezSummary() {
  if (!lezSummaryStrip) return;
  try {
    const resp = await fetch("/v1/lez/summary", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const s = await resp.json();
    lezSummaryStrip.textContent =
      `Denetim: ${s.total_inspections} | Uyumlu: ${s.compliant_count} `
      + `| İhlal: ${s.violation_count} `
      + `| Toplam Ceza: ${Number(s.total_fine_amount || 0).toFixed(2)} ${s.currency}`;
  } catch (_err) {}
}

async function inspectLezPlate() {
  const plateText = (lezPlateInput ? lezPlateInput.value : "").trim();
  const dayOfMonth = Math.min(31, Math.max(1, parseInt(lezDayInput ? lezDayInput.value : "15", 10) || 15));
  const countryCode = countrySelect ? (countrySelect.value || "TR") : "TR";
  if (plateText.length < 2) {
    if (lezResultMsg) lezResultMsg.textContent = "Lütfen en az 2 karakterli bir plaka girin.";
    return;
  }
  const resp = await fetch("/v1/lez/inspect", {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      plate_text: plateText,
      country_code: countryCode,
      day_of_month: dayOfMonth,
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    if (lezResultMsg) lezResultMsg.textContent = `Hata: ${data.message || resp.status}`;
    return;
  }
  const msg = data.is_compliant
    ? `${data.plate_text}: UYUMLU (${data.emission_class})`
    : `${data.plate_text}: İHLAL (${data.violation_reason || "emisyon"}) - ${data.fine_amount} ${data.currency}`;
  if (lezResultMsg) lezResultMsg.textContent = msg;
  showToast("LEZ Denetimi", msg, data.is_compliant ? "ok" : "warn");
  await loadLezSummary();
}

if (lezInspectBtn) lezInspectBtn.addEventListener("click", inspectLezPlate);
if (refreshLezBtn) refreshLezBtn.addEventListener("click", loadLezSummary);

function readFileAsBase64Payload(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const dataUrl = String(reader.result || "");
      const parts = dataUrl.split(",", 2);
      resolve({
        image_base64: parts[1] || "",
        mime_type: file.type || "image/png",
        country_code: countrySelect ? (countrySelect.value || null) : null,
      });
    };
    reader.onerror = () => reject(new Error("File read failed"));
    reader.readAsDataURL(file);
  });
}

if (runBatchScanBtn) {
  runBatchScanBtn.addEventListener("click", async () => {
    const files = batchFilesInput && batchFilesInput.files ? Array.from(batchFilesInput.files).slice(0, 16) : [];
    if (files.length === 0) {
      if (batchScanStatus) batchScanStatus.textContent = "Lütfen en az 1 araç görseli seçin.";
      return;
    }
    if (batchScanStatus) batchScanStatus.textContent = `${files.length} görsel taranıyor...`;
    const items = await Promise.all(files.map(readFileAsBase64Payload));
    const resp = await fetch("/v1/predict/batch", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ items }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      if (batchScanStatus) batchScanStatus.textContent = `Hata: ${data.message || resp.status}`;
      return;
    }
    const results = data.results || [];
    lastBatchRows = [];
    if (batchScanResults) {
      batchScanResults.innerHTML = results
        .map((res, idx) => {
          const fname = files[idx] ? files[idx].name : `frame_${idx + 1}`;
          const plates = res.plates || [];
          if (plates.length === 0) {
            lastBatchRows.push({ file_name: fname, plate_text: "", country_code: "", confidence: 0, valid: false });
            return `<div class="audit-item"><strong>${escapeHtml(fname)}</strong><span class="meta">Plaka bulunamadı</span></div>`;
          }
          return plates
            .map((p) => {
              lastBatchRows.push({
                file_name: fname,
                plate_text: p.plate_text,
                country_code: p.country_code,
                confidence: p.combined_confidence,
                valid: p.is_valid_format,
              });
              const pct = Math.round(Number(p.combined_confidence || 0) * 100);
              return (
                `<div class="audit-item">`
                + `<span><strong>${escapeHtml(p.plate_text)}</strong> (${escapeHtml(fname)})</span>`
                + `<span class="badge">${pct}% &middot; ${escapeHtml(p.country_code)}</span>`
                + `</div>`
              );
            })
            .join("");
        })
        .join("");
    }
    if (batchScanStatus) {
      batchScanStatus.textContent = `Tamamlandı: ${results.length} görsel, ${data.total_plates} plaka (${Number(data.batch_latency_ms || 0).toFixed(1)} ms)`;
    }
    if (rawJson) rawJson.textContent = JSON.stringify(data, null, 2);
    showToast("Toplu Tarama Tamamlandı", `${results.length} görselde ${data.total_plates} plaka bulundu`, "ok");
  });
}

if (exportBatchCsvBtn) {
  exportBatchCsvBtn.addEventListener("click", () => {
    if (lastBatchRows.length === 0) return;
    const header = "file_name,plate_text,country_code,confidence,valid";
    const lines = lastBatchRows.map((r) => {
      const safeFile = String(r.file_name || "").replace(/"/g, '""');
      const safePlate = String(r.plate_text || "").replace(/"/g, '""');
      return `"${safeFile}","${safePlate}",${r.country_code},${Number(r.confidence || 0).toFixed(4)},${Boolean(r.valid)}`;
    });
    const blob = new Blob([`${header}\n${lines.join("\n")}\n`], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "batch_plates.csv";
    a.click();
    URL.revokeObjectURL(url);
  });
}

if (wlBulkImportBtn) {
  wlBulkImportBtn.addEventListener("click", async () => {
    const rawText = (wlBulkInput ? wlBulkInput.value : "").trim();
    const defaultCat = wlBulkDefaultCategory ? wlBulkDefaultCategory.value : "vip";
    const country = countrySelect ? (countrySelect.value || "TR") : "TR";
    const validCats = new Set(["stolen", "blocklist", "vip", "allowlist"]);
    const entries = rawText
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => {
        const parts = line.split(/[,;]/).map((p) => p.trim());
        const plateText = parts[0] || "";
        const catCandidate = (parts[1] || "").toLowerCase();
        const category = validCats.has(catCandidate) ? catCandidate : defaultCat;
        const note = parts.slice(2).join(", ");
        return { plate_text: plateText, country_code: country, category, note };
      })
      .filter((item) => item.plate_text.length >= 2);
    if (entries.length === 0) {
      if (wlBulkStatusMsg) wlBulkStatusMsg.textContent = "Geçerli en az 1 plaka satırı girin.";
      return;
    }
    const resp = await fetch("/v1/watchlist/bulk", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ entries }),
    });
    const data = await resp.json();
    if (wlBulkStatusMsg) {
      wlBulkStatusMsg.textContent = resp.ok
        ? `${entries.length} plaka eklendi (Toplam: ${data.count}).`
        : `Hata: ${data.message || resp.status}`;
    }
    if (resp.ok) {
      if (wlBulkInput) wlBulkInput.value = "";
      showToast("Toplu Watchlist", `${entries.length} plaka içe aktarıldı`, "ok");
      await loadWatchlist();
    }
  });
}

async function loadShadowPanel() {
  if (!isAdminUser()) return;
  try {
    const [sumResp, recResp] = await Promise.all([
      fetch("/v1/shadow/summary", { headers: getApiHeaders() }),
      fetch("/v1/shadow/records?limit=20", { headers: getApiHeaders() }),
    ]);
    if (sumResp.status === 503) {
      if (shadowSummaryStrip) shadowSummaryStrip.textContent = "Shadow A/B runner yapılandırılmadı.";
    } else if (sumResp.ok && shadowSummaryStrip) {
      const s = await sumResp.json();
      const pct = Math.round(Number(s.agreement_rate || 0) * 100);
      shadowSummaryStrip.textContent =
        `Örnek: ${s.total_samples} | Uyum: %${pct} `
        + `| Gecikme Farkı: ${Number(s.mean_latency_delta_ms || 0).toFixed(1)} ms`
        + `${s.promote_recommended ? " [Terfi Uygun]" : ""}`;
    }
    if (recResp.ok && shadowRecordsList) {
      const r = await recResp.json();
      const recs = r.records || [];
      if (recs.length === 0) {
        shadowRecordsList.textContent = "Henüz shadow karşılaştırma kaydı yok.";
      } else {
        shadowRecordsList.innerHTML = recs
          .slice()
          .reverse()
          .map((item) => {
            const cls = item.exact_agreement ? "cat-allowlist" : "cat-stolen";
            const txt = item.exact_agreement ? "EŞLEŞTİ" : "FARKLI";
            return (
              `<div class="audit-item">`
              + `<span><strong>${escapeHtml((item.primary_plates || []).join(",") || "--")}</strong>`
              + ` vs ${escapeHtml((item.candidate_plates || []).join(",") || "--")}`
              + ` <span class="cat-pill ${cls}">${txt}</span></span>`
              + `<span class="badge">${escapeHtml(item.sample_id)}</span>`
              + `</div>`
            );
          })
          .join("");
      }
    }
  } catch (_err) {}
}

if (refreshShadowBtn) refreshShadowBtn.addEventListener("click", loadShadowPanel);

if (clearShadowBtn) {
  clearShadowBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/shadow/records", {
      method: "DELETE",
      headers: getApiHeaders(),
    });
    if (shadowSummaryStrip && resp.status === 503) {
      shadowSummaryStrip.textContent = "Shadow A/B runner yapılandırılmadı.";
      return;
    }
    await loadShadowPanel();
  });
}

if (runDriftEvalBtn) {
  runDriftEvalBtn.addEventListener("click", async () => {
    const parseNums = (str) =>
      String(str || "")
        .split(",")
        .map((x) => parseFloat(x.trim()))
        .filter((n) => Number.isFinite(n));
    const brightness = parseNums(driftBrightnessInput ? driftBrightnessInput.value : "");
    const contrast = parseNums(driftContrastInput ? driftContrastInput.value : "");
    const confidences = parseNums(driftConfInput ? driftConfInput.value : "");
    if (!brightness.length || !contrast.length || !confidences.length) {
      if (driftResultMsg) driftResultMsg.textContent = "Geçerli sayısal değer listeleri girin.";
      return;
    }
    const resp = await fetch("/v1/monitoring/drift", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ brightness, contrast, confidences }),
    });
    const data = await resp.json();
    if (driftResultMsg) {
      driftResultMsg.textContent = resp.ok
        ? `Durum: ${data.status} | Maks PSI: ${Number(data.max_psi || 0).toFixed(4)} `
          + `(Parlaklık: ${Number(data.brightness_psi || 0).toFixed(3)}, Güven: ${Number(data.confidence_psi || 0).toFixed(3)})`
        : `Bilgi (${resp.status}): ${data.message || "Drift değerlendirmesi yapılamadı"}`;
    }
  });
}

async function loadEnforcementPanel() {
  if (!isAdminUser()) return;
  try {
    const [sumResp, tktResp] = await Promise.all([
      fetch("/v1/enforcement/summary", { headers: getApiHeaders() }),
      fetch("/v1/enforcement/tickets", { headers: getApiHeaders() }),
    ]);
    if (sumResp.ok && enfSummaryStrip) {
      const s = await sumResp.json();
      enfSummaryStrip.textContent =
        `Bilet: ${s.tickets_issued} | Muaf Atlanan: ${s.exempt_skipped} `
        + `| Toplam Ceza: ${Number(s.total_fine_amount || 0).toFixed(2)} ${s.currency}`;
    }
    if (tktResp.ok && enfTicketsList) {
      const t = await tktResp.json();
      const tickets = t.tickets || [];
      if (tickets.length === 0) {
        enfTicketsList.textContent = "Henüz kesilmiş ihlal bileti yok.";
      } else {
        enfTicketsList.innerHTML = tickets
          .slice()
          .reverse()
          .map((item) => (
            `<div class="audit-item">`
            + `<span><strong>${escapeHtml(item.plate_text)}</strong>`
            + `<span class="cat-pill cat-stolen">${escapeHtml(item.violation_type)}</span>`
            + ` ${escapeHtml(item.zone_id)}</span>`
            + `<span class="badge">${escapeHtml(Number(item.fine_amount).toFixed(0))} ${escapeHtml(item.currency)}</span>`
            + `</div>`
          ))
          .join("");
      }
    }
  } catch (_err) {}
}

if (enfRegisterRuleBtn) {
  enfRegisterRuleBtn.addEventListener("click", async () => {
    const zoneId = (enfZoneInput ? enfZoneInput.value : "").trim();
    const vType = enfTypeSelect ? enfTypeSelect.value : "red_light";
    const fine = Math.max(0, Number(enfFineInput ? enfFineInput.value : 1500));
    if (!zoneId) return;
    const resp = await fetch("/v1/enforcement/rule", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        zone_id: zoneId,
        violation_type: vType,
        fine_amount: fine,
        currency: "TRY",
      }),
    });
    const data = await resp.json();
    if (enfRuleMsg) {
      enfRuleMsg.textContent = resp.ok
        ? `Kural eklendi: ${data.zone_id} (${data.violation_type} - ${data.fine_amount} ${data.currency})`
        : `Hata: ${data.message || resp.status}`;
    }
  });
}

if (enfAddExemptBtn) {
  enfAddExemptBtn.addEventListener("click", async () => {
    const plateText = (enfExemptPlateInput ? enfExemptPlateInput.value : "").trim();
    if (plateText.length < 2) return;
    const resp = await fetch("/v1/enforcement/exempt", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plateText,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
      }),
    });
    const data = await resp.json();
    if (enfRuleMsg) {
      enfRuleMsg.textContent = resp.ok
        ? `Muafiyet eklendi: ${data.plate_text}`
        : `Hata: ${data.message || resp.status}`;
    }
  });
}

if (enfEvaluateBtn) {
  enfEvaluateBtn.addEventListener("click", async () => {
    const zoneId = (enfEvalZoneInput ? enfEvalZoneInput.value : "").trim();
    const plateText = (enfEvalPlateInput ? enfEvalPlateInput.value : "").trim();
    const signalPhase = enfSignalSelect ? enfSignalSelect.value : "red";
    if (!zoneId || plateText.length < 2) return;
    const resp = await fetch("/v1/enforcement/evaluate", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        zone_id: zoneId,
        plate_text: plateText,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        timestamp_ms: Date.now(),
        confidence: 0.95,
        signal_phase: signalPhase,
        signal_elapsed_ms: 1500,
      }),
    });
    const data = await resp.json();
    if (enfRuleMsg) {
      enfRuleMsg.textContent = resp.ok
        ? (data.issued ? `CEZA KESİLDİ: ${data.ticket.plate_text}` : "İhlal oluşmadı (muaf/uyumlu).")
        : `Hata: ${data.message || resp.status}`;
    }
    await loadEnforcementPanel();
  });
}

if (refreshEnfBtn) refreshEnfBtn.addEventListener("click", loadEnforcementPanel);

async function loadTollSummary() {
  if (!isAdminUser() || !tollSummaryStrip) return;
  try {
    const resp = await fetch("/v1/toll/summary", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const s = await resp.json();
    tollSummaryStrip.textContent =
      `Geçiş: ${s.total_passages} | Ödenen: ${Number(s.total_collected_revenue || 0).toFixed(2)} ${s.currency}`
      + ` | Ödenmemiş İhlal: ${s.violation_count} (${Number(s.total_unpaid_amount || 0).toFixed(2)} ${s.currency})`;
  } catch (_err) {}
}

if (tollRegisterBtn) {
  tollRegisterBtn.addEventListener("click", async () => {
    const plateText = (tollPlateInput ? tollPlateInput.value : "").trim();
    const vehicleClass = tollClassSelect ? tollClassSelect.value : "passenger";
    const balance = Math.max(0, Number(tollBalanceInput ? tollBalanceInput.value : 0));
    if (plateText.length < 2) return;
    const resp = await fetch("/v1/toll/account", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plateText,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        vehicle_class: vehicleClass,
        balance,
      }),
    });
    const data = await resp.json();
    if (tollResultMsg) {
      tollResultMsg.textContent = resp.ok
        ? `Hesap kaydedildi: ${data.plate_text} [${data.vehicle_class}] Bakiye: ${data.balance}`
        : `Hata: ${data.message || resp.status}`;
    }
  });
}

if (tollTopupBtn) {
  tollTopupBtn.addEventListener("click", async () => {
    const plateText = (tollTopupPlateInput ? tollTopupPlateInput.value : "").trim();
    const amount = Number(tollTopupAmountInput ? tollTopupAmountInput.value : 0);
    if (plateText.length < 2 || amount <= 0) return;
    const resp = await fetch("/v1/toll/top-up", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plateText,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        amount,
      }),
    });
    const data = await resp.json();
    if (tollResultMsg) {
      tollResultMsg.textContent = resp.ok
        ? `Bakiye yüklendi: ${data.plate_text} -> Yeni bakiye: ${data.balance}`
        : `Hata: ${data.message || resp.status}`;
    }
  });
}

if (tollPassageBtn) {
  tollPassageBtn.addEventListener("click", async () => {
    const plateText = (tollPassPlateInput ? tollPassPlateInput.value : "").trim();
    if (plateText.length < 2) return;
    const resp = await fetch("/v1/toll/passage", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plateText,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        timestamp_ms: Date.now(),
      }),
    });
    const data = await resp.json();
    if (tollResultMsg) {
      tollResultMsg.textContent = resp.ok
        ? `Geçiş [${data.status}]: ${data.plate_text} | Ücret: ${data.total_fee} ${data.currency}`
        : `Hata: ${data.message || resp.status}`;
    }
    if (resp.ok && data.status === "unpaid_violation") {
      showToast("Gişe İhlali", `${data.plate_text} yetersiz bakiye!`, "warn");
    }
    await loadTollSummary();
  });
}

if (refreshTollBtn) refreshTollBtn.addEventListener("click", loadTollSummary);

async function loadWebhookDeliveries() {
  if (!isAdminUser()) return;
  try {
    const resp = await fetch("/v1/webhooks/deliveries?limit=20", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    if (whSummaryStrip) {
      whSummaryStrip.textContent =
        `Toplam: ${d.total_dispatched} | İletilen: ${d.delivered_count} | Dead-Letter: ${d.dead_letter_count}`;
    }
    if (whDeliveriesList) {
      const items = d.deliveries || [];
      whDeliveriesList.innerHTML = items.length === 0
        ? '<div class="meta">Henüz webhook teslimatı yok.</div>'
        : items.slice().reverse().map((rec) => {
          const stCls = rec.delivered ? "cat-allowlist" : "cat-stolen";
          const stTxt = rec.delivered ? "İletildi" : "Başarısız";
          return (
            `<div class="audit-item"><span><strong>${escapeHtml(rec.event_id)}</strong>`
            + `<span class="cat-pill ${stCls}">${stTxt}</span></span>`
            + `<span class="meta">HTTP ${escapeHtml(rec.status_code ?? "--")}</span></div>`
          );
        }).join("");
    }
  } catch (_err) {}
}

async function loadTamperAlerts() {
  if (!isAdminUser() || !tamperAlertsList) return;
  try {
    const resp = await fetch("/v1/camera/tamper/alerts", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const alerts = data.alerted_cameras || [];
    tamperAlertsList.innerHTML = alerts.length === 0
      ? '<div class="meta">Alarmlı kamera yok.</div>'
      : alerts.map((cam) => `<div class="audit-item"><strong>${escapeHtml(cam)}</strong><span class="cat-pill cat-stolen">SABOTAJ ALARMI</span></div>`).join("");
  } catch (_err) {}
}

if (refreshWebhooksBtn) refreshWebhooksBtn.addEventListener("click", loadWebhookDeliveries);
if (refreshTamperBtn) refreshTamperBtn.addEventListener("click", loadTamperAlerts);

if (sendTestWebhookBtn) {
  sendTestWebhookBtn.addEventListener("click", async () => {
    const plate = (whTestPlateInput ? whTestPlateInput.value : "").trim() || "34TEST01";
    const note = (whTestNoteInput ? whTestNoteInput.value : "").trim() || "ui_test";
    const resp = await fetch("/v1/webhooks/test", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plate,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        note,
      }),
    });
    const data = await resp.json();
    if (!resp.ok && whSummaryStrip) {
      whSummaryStrip.textContent = `Webhook Hatası: ${data.message || resp.status}`;
    } else {
      showToast("Webhook Gönderildi", `Durum: ${data.delivered ? "Başarılı" : "Dead-Letter"}`, data.delivered ? "ok" : "warn");
    }
    await loadWebhookDeliveries();
  });
}

if (replayWebhooksBtn) {
  replayWebhooksBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/webhooks/replay", {
      method: "POST",
      headers: getApiHeaders(),
    });
    const data = await resp.json();
    if (!resp.ok && whSummaryStrip) {
      whSummaryStrip.textContent = `Tekrar Deneme Hatası: ${data.message || resp.status}`;
    } else {
      showToast("Webhook Tekrar Denendi", `Başarılı: ${data.succeeded_count}/${data.replayed_count}`, "info");
    }
    await loadWebhookDeliveries();
  });
}

if (checkTamperBtn) {
  checkTamperBtn.addEventListener("click", async () => {
    const camId = (tamperCamIdInput ? tamperCamIdInput.value : "").trim() || "gate-in-1";
    const file = tamperFileInput && tamperFileInput.files ? tamperFileInput.files[0] : null;
    if (!file) {
      if (tamperResultMsg) tamperResultMsg.textContent = "Lütfen test için bir kamera görüntüsü seçin.";
      return;
    }
    const dataUrl = await new Promise((resolve) => {
      const r = new FileReader();
      r.onload = () => resolve(r.result);
      r.readAsDataURL(file);
    });
    const b64 = String(dataUrl).split(",")[1];
    const resp = await fetch("/v1/camera/tamper/check", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        camera_id: camId,
        image_base64: b64,
        mime_type: file.type || "image/png",
        calibrate_reference: tamperCalibrateCheck ? Boolean(tamperCalibrateCheck.checked) : false,
      }),
    });
    const data = await resp.json();
    if (tamperResultMsg) {
      tamperResultMsg.textContent = resp.ok
        ? `[${data.camera_id}] Parlaklık: ${Number(data.mean_brightness).toFixed(1)}, Netlik: ${Number(data.sharpness_score).toFixed(1)} | Durum: ${data.is_compromised ? "BOZUK/SABOTAJ" : "SAĞLAM"}`
        : `Hata: ${data.message || resp.status}`;
    }
    if (resp.ok && data.maintenance_alert_triggered) {
      showToast("Kamera Bakım Alarmı", `${data.camera_id} sabotaj/karartma tespit edildi!`, "err");
      playAlertBeep();
    }
    await loadTamperAlerts();
  });
}

async function loadParkingSubscriptions() {
  if (!subscriptionsList) return;
  try {
    const resp = await fetch("/v1/parking/subscriptions", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const subs = data.subscriptions || [];
    if (subs.length === 0) {
      subscriptionsList.textContent = "Henüz aktif abonelik yok.";
      return;
    }
    const nowMs = Date.now();
    subscriptionsList.innerHTML = subs
      .map((s) => {
        const safePlate = escapeHtml(s.plate_text);
        const safeCountry = escapeHtml(s.country_code || "TR");
        const safeHolder = escapeHtml(s.holder_name || "Abone");
        const validStr = escapeHtml(new Date(s.valid_until_epoch_ms).toLocaleDateString("tr-TR"));
        const isExpired = Number(s.valid_until_epoch_ms) < nowMs;
        const badgeCls = isExpired ? "cat-stolen" : "cat-allowlist";
        const badgeTxt = isExpired ? "Süresi Doldu" : "Aktif";
        return (
          `<div class="audit-item">`
          + `<span><strong>${safePlate}</strong> (${safeHolder}) <span class="cat-pill ${badgeCls}">${badgeTxt}</span> &middot; Bitiş: ${validStr}</span>`
          + `<button type="button" class="mini-action-btn" data-del-sub-plate="${safePlate}" data-del-sub-country="${safeCountry}">İptal</button>`
          + `</div>`
        );
      })
      .join("");
  } catch (_err) {}
}

if (refreshSubsBtn) refreshSubsBtn.addEventListener("click", loadParkingSubscriptions);

if (addSubBtn) {
  addSubBtn.addEventListener("click", async () => {
    const plateText = (subPlateInput ? subPlateInput.value : "").trim();
    const holderName = (subHolderInput ? subHolderInput.value : "").trim();
    const days = Math.max(1, parseInt(subDaysInput ? subDaysInput.value : "30", 10) || 30);
    if (plateText.length < 2) return;
    const validUntil = Date.now() + days * 24 * 60 * 60 * 1000;
    const resp = await fetch("/v1/parking/subscriptions", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plateText,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        holder_name: holderName,
        plan_name: `${days}_days`,
        valid_until_epoch_ms: validUntil,
        free_parking: true,
      }),
    });
    const data = await resp.json();
    if (subStatusMsg) {
      subStatusMsg.textContent = resp.ok
        ? `Abonelik tanımlandı: ${data.plate_text} (${days} gün)`
        : `Hata: ${data.message || resp.status}`;
    }
    if (resp.ok && subPlateInput) subPlateInput.value = "";
    await loadParkingSubscriptions();
  });
}

if (subscriptionsList) {
  subscriptionsList.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-del-sub-plate]");
    if (!btn) return;
    const plateEnc = encodeURIComponent(btn.dataset.delSubPlate || "");
    const countryEnc = encodeURIComponent(btn.dataset.delSubCountry || "TR");
    await fetch(`/v1/parking/subscriptions?plate_text=${plateEnc}&country_code=${countryEnc}`, {
      method: "DELETE",
      headers: getApiHeaders(),
    });
    await loadParkingSubscriptions();
  });
}

function openParkingReceipt(sessionId, plateText, minsText, feeText, currText, qrSvgHtml) {
  if (!receiptModal || !receiptBody) return;
  if (receiptQrSlot) {
    if (qrSvgHtml) {
      receiptQrSlot.innerHTML = qrSvgHtml;
      receiptQrSlot.classList.remove("hidden");
    } else {
      receiptQrSlot.innerHTML = "";
      receiptQrSlot.classList.add("hidden");
    }
  }
  receiptBody.textContent =
    `Oturum No : ${sessionId}\n`
    + `Plaka     : ${plateText}\n`
    + `Süre      : ${minsText} dk\n`
    + `Toplam    : ${feeText} ${currText}\n`
    + `Tarih     : ${new Date().toLocaleString("tr-TR")}\n`
    + `-------------------------------\n`
    + `Teşekkür ederiz.`;
  receiptModal.classList.remove("hidden");
}

if (parkingClosedList) {
  parkingClosedList.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-rec-plate]");
    if (!btn) return;
    openParkingReceipt(
      btn.dataset.recId || "-",
      btn.dataset.recPlate || "-",
      btn.dataset.recMins || "0",
      btn.dataset.recFee || "0.00",
      btn.dataset.recCurr || "TRY"
    );
  });
}

if (printReceiptBtn) {
  printReceiptBtn.addEventListener("click", () => {
    if (window.print) window.print();
  });
}

if (closeReceiptBtn) {
  closeReceiptBtn.addEventListener("click", () => {
    if (receiptModal) receiptModal.classList.add("hidden");
  });
}

if (journeyRecordBtn) {
  journeyRecordBtn.addEventListener("click", async () => {
    const camId = (journeyCamInput ? journeyCamInput.value : "").trim();
    const plateText = (journeyPlateInput ? journeyPlateInput.value : "").trim();
    if (!camId || plateText.length < 2) return;
    const resp = await fetch("/v1/journey/sighting", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        camera_id: camId,
        plate_text: plateText,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        timestamp_ms: Date.now(),
        confidence: 0.95,
      }),
    });
    const data = await resp.json();
    if (journeyTimelineList) {
      journeyTimelineList.textContent = resp.ok
        ? `Kaydedildi: ${data.plate_text} @ ${data.camera_id}`
        : `Hata: ${data.message || resp.status}`;
    }
  });
}

if (journeyQueryBtn) {
  journeyQueryBtn.addEventListener("click", async () => {
    const plateText = (journeyQueryPlateInput ? journeyQueryPlateInput.value : "").trim();
    if (!journeyTimelineList || plateText.length < 2) return;
    const resp = await fetch("/v1/journey/query", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plateText,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
      }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      journeyTimelineList.textContent = `Hata: ${data.message || resp.status}`;
      return;
    }
    const legs = data.legs || [];
    const header =
      `<div class="audit-item"><strong>${escapeHtml(data.plate_text)}</strong>`
      + `<span>${escapeHtml(data.sightings_count)} görülme &middot; ${Number(data.total_distance_km || 0).toFixed(2)} km</span></div>`;
    const stepsHtml = legs.length === 0
      ? `<div class="timeline-step"><span class="timeline-dot"></span><div>Kameralar: ${escapeHtml((data.visited_camera_ids || []).join(" -> "))}</div></div>`
      : legs.map((leg) => {
        const spd = leg.estimated_speed_kmh !== null ? `${Number(leg.estimated_speed_kmh).toFixed(1)} km/s` : "--";
        const anom = leg.is_cloned_plate_anomaly ? ' <span class="cat-pill cat-stolen">KLON ŞÜPHESİ</span>' : "";
        return (
          `<div class="timeline-step"><span class="timeline-dot"></span>`
          + `<div><strong>${escapeHtml(leg.from_camera_id)} &rarr; ${escapeHtml(leg.to_camera_id)}</strong>${anom}`
          + `<div class="meta">${Number(leg.distance_km).toFixed(2)} km &middot; ${Number(leg.duration_seconds).toFixed(1)} sn &middot; ${escapeHtml(spd)}</div></div></div>`
        );
      }).join("");
    journeyTimelineList.innerHTML = header + stepsHtml;
  });
}

document.addEventListener("keydown", (event) => {
  const tag = (event.target && event.target.tagName) ? event.target.tagName.toUpperCase() : "";
  if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
  if (!event.altKey) return;
  const key = event.key.toLowerCase();
  if (key === "s" && scanImageBtn) {
    event.preventDefault();
    scanImageBtn.click();
  } else if (key === "b" && manualBarrierBtn) {
    event.preventDefault();
    manualBarrierBtn.click();
  } else if (key === "d" && themeToggleBtn) {
    event.preventDefault();
    themeToggleBtn.click();
  }
});

try {
  if (window.localStorage) {
    applyThemePreference(window.localStorage.getItem("pv_theme") || "light");
    applyAccentPreference(window.localStorage.getItem("pv_accent") || "blue");
    applySidebarCollapsedPreference(window.localStorage.getItem("pv_sidebar_collapsed") === "1");
    const savedSound = window.localStorage.getItem("pv_sound_enabled");
    applySoundPreference(savedSound !== "0");
  }
} catch (_err) {}

function updateDesktopNotifyButton() {
  if (!desktopNotifyBtn) return;
  desktopNotifyBtn.textContent = desktopNotifyEnabled ? "Bildirim: Açık" : "Bildirim: Kapalı";
}

function sendBrowserNotification(ev) {
  if (!desktopNotifyEnabled || typeof Notification === "undefined") return;
  if (Notification.permission !== "granted") return;
  try {
    new Notification("Plate-Vision", { body: ev.summary || ev.plate_text || ev.event_type });
  } catch (_err) {}
}

function handleIncomingRealtimeEvent(ev) {
  if (!ev || typeof ev.event_id !== "number") return;
  if (ev.event_id <= lastStreamEventId) return;
  lastStreamEventId = ev.event_id;
  const line = `[#${ev.event_id}] ${ev.summary}`;
  recentStreamLines.unshift(line);
  if (recentStreamLines.length > 5) recentStreamLines.pop();
  if (liveEventFeedStrip) {
    liveEventFeedStrip.innerHTML = recentStreamLines.map((item) => escapeHtml(item)).join(" &middot; ");
  }
  if (ev.severity === "alert") {
    showToast("Anlık Alarm", ev.summary, "err");
    playAlertBeep();
    sendBrowserNotification(ev);
  } else if (ev.severity === "warn") {
    showToast("Canlı Uyarı", ev.summary, "warn");
  }
}

function stopRealtimeEventStream() {
  if (sseAbortController) {
    sseAbortController.abort();
    sseAbortController = null;
  }
  if (liveStreamStatusPill) {
    liveStreamStatusPill.textContent = "Canlı Akış: Kapalı";
    liveStreamStatusPill.classList.remove("stream-online");
  }
}

async function startRealtimeEventStream() {
  stopRealtimeEventStream();
  try {
    const recResp = await fetch(`/v1/events/recent?limit=8`, { headers: getApiHeaders() });
    if (recResp.ok) {
      const recData = await recResp.json();
      if (typeof recData.last_event_id === "number") {
        lastStreamEventId = Math.max(lastStreamEventId, recData.last_event_id);
      }
      const evs = recData.events || [];
      if (liveEventFeedStrip && evs.length > 0) {
        liveEventFeedStrip.innerHTML = evs
          .slice(-4)
          .reverse()
          .map((e) => escapeHtml(`[#${e.event_id}] ${e.summary}`))
          .join(" &middot; ");
      }
    }
  } catch (_err) {}

  sseAbortController = new AbortController();
  const signal = sseAbortController.signal;
  if (liveStreamStatusPill) {
    liveStreamStatusPill.textContent = "Canlı Akış: Aktif";
    liveStreamStatusPill.classList.add("stream-online");
  }
  try {
    const resp = await fetch(`/v1/events/stream?after_id=${lastStreamEventId}`, {
      headers: getApiHeaders(),
      signal,
    });
    if (!resp.ok || !resp.body || !resp.body.getReader) {
      if (liveStreamStatusPill) {
        liveStreamStatusPill.textContent = "Canlı Akış: Hata";
        liveStreamStatusPill.classList.remove("stream-online");
      }
      return;
    }
    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";
    while (!signal.aborted) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split(/\r?\n/);
      buffer = lines.pop() || "";
      for (const line of lines) {
        if (!line.startsWith("data:")) continue;
        const jsonText = line.slice(5).trim();
        if (!jsonText) continue;
        try {
          handleIncomingRealtimeEvent(JSON.parse(jsonText));
        } catch (_err) {}
      }
    }
  } catch (_err) {
    if (!signal.aborted && liveStreamStatusPill) {
      liveStreamStatusPill.textContent = "Canlı Akış: Kesildi";
      liveStreamStatusPill.classList.remove("stream-online");
    }
  }
}

if (desktopNotifyBtn) {
  desktopNotifyBtn.addEventListener("click", async () => {
    if (!desktopNotifyEnabled && typeof Notification !== "undefined" && Notification.requestPermission) {
      try {
        await Notification.requestPermission();
      } catch (_err) {}
    }
    desktopNotifyEnabled = !desktopNotifyEnabled;
    updateDesktopNotifyButton();
    try {
      if (window.localStorage) {
        window.localStorage.setItem("pv_desktop_notify", desktopNotifyEnabled ? "1" : "0");
      }
    } catch (_err) {}
  });
}

try {
  if (window.localStorage) {
    desktopNotifyEnabled = window.localStorage.getItem("pv_desktop_notify") === "1";
    updateDesktopNotifyButton();
  }
} catch (_err) {}

updateLiveDateBadge();
updateHeroSystemClock();

const I18N_DICT = {
  tr: {
    login_subtitle: "Devam etmek için rolünüzle giriş yapın",
    login_username: "Kullanıcı Adı",
    login_password: "Şifre",
    login_submit: "Giriş Yap",
    nav_dashboard: "Yönetim Paneli",
    nav_image: "Görsel Tarama",
    nav_video: "Kamera & Video Takip",
    nav_camera: "Webcam Kapısı",
    nav_parking: "İçerideki Araçlar",
    nav_cameras: "Çoklu Kamera & Bariyer",
    nav_corridor: "Rota & Hız Koridoru",
    nav_fleet_lez: "Filo & LEZ",
    btn_change_pwd: "Şifre",
    btn_logout: "Çıkış Yap",
    pwd_modal_title: "Şifre Değiştir",
    pwd_save_btn: "Güncelle",
    btn_close: "Kapat",
  },
  en: {
    login_subtitle: "Sign in with your role to continue",
    login_username: "Username",
    login_password: "Password",
    login_submit: "Sign In",
    nav_dashboard: "Dashboard",
    nav_image: "Image Scan",
    nav_video: "Camera & Video",
    nav_camera: "Webcam Gate",
    nav_parking: "Active Vehicles",
    nav_cameras: "Multi-Camera",
    nav_corridor: "Journey & Corridor",
    nav_fleet_lez: "Fleet & LEZ",
    btn_change_pwd: "Password",
    btn_logout: "Sign Out",
    pwd_modal_title: "Change Password",
    pwd_save_btn: "Update",
    btn_close: "Close",
  },
};

function applyLanguagePreference(lang) {
  const normalized = lang === "en" ? "en" : "tr";
  const dict = I18N_DICT[normalized] || I18N_DICT.tr;
  document.documentElement.lang = normalized;
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    const key = el.getAttribute("data-i18n");
    if (key && dict[key]) {
      el.textContent = dict[key];
    }
  });
  if (langToggleBtn) {
    langToggleBtn.textContent = normalized === "en" ? "TR" : "EN";
  }
  try {
    if (window.localStorage) window.localStorage.setItem("pv_lang", normalized);
  } catch (_err) {}
}

if (langToggleBtn) {
  langToggleBtn.addEventListener("click", () => {
    const nextLang = document.documentElement.lang === "en" ? "tr" : "en";
    applyLanguagePreference(nextLang);
  });
}

if (changeMyPwdBtn) {
  changeMyPwdBtn.addEventListener("click", () => {
    if (currentPwdInput) currentPwdInput.value = "";
    if (newSelfPwdInput) newSelfPwdInput.value = "";
    if (selfPwdMsg) selfPwdMsg.textContent = "Mevcut şifrenizi doğrulayarak yeni şifre belirleyin.";
    if (changePasswordModal) changePasswordModal.classList.remove("hidden");
  });
}

if (closePwdModalBtn) {
  closePwdModalBtn.addEventListener("click", () => {
    if (changePasswordModal) changePasswordModal.classList.add("hidden");
  });
}

if (submitSelfPwdBtn) {
  submitSelfPwdBtn.addEventListener("click", async () => {
    const curPwd = currentPwdInput ? currentPwdInput.value : "";
    const newPwd = newSelfPwdInput ? newSelfPwdInput.value : "";
    if (!curPwd || newPwd.length < 4) {
      if (selfPwdMsg) selfPwdMsg.textContent = "Mevcut şifreyi ve en az 4 karakterli yeni şifreyi girin.";
      return;
    }
    const resp = await fetch("/v1/auth/me/password", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ current_password: curPwd, new_password: newPwd }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      if (selfPwdMsg) selfPwdMsg.textContent = `Hata: ${data.message || resp.status}`;
      return;
    }
    if (changePasswordModal) changePasswordModal.classList.add("hidden");
    showToast("Şifre Güncellendi", `${data.username} şifresi değiştirildi`, "ok");
  });
}

if (adminResetPwdBtn) {
  adminResetPwdBtn.addEventListener("click", async () => {
    const targetUser = (adminResetUserInput ? adminResetUserInput.value : "").trim();
    const newPwd = adminResetPwdInput ? adminResetPwdInput.value : "";
    if (!targetUser || newPwd.length < 4) {
      if (userMgmtMsg) userMgmtMsg.textContent = "Kullanıcı adı ve en az 4 karakterli şifre girin.";
      return;
    }
    const resp = await fetch(`/v1/auth/users/${encodeURIComponent(targetUser)}/password`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ new_password: newPwd }),
    });
    const data = await resp.json();
    if (userMgmtMsg) {
      userMgmtMsg.textContent = resp.ok
        ? `${data.username} şifresi sıfırlandı.`
        : `Hata: ${data.message || resp.status}`;
    }
    if (resp.ok && adminResetPwdInput) adminResetPwdInput.value = "";
  });
}

try {
  if (window.localStorage) {
    applyLanguagePreference(window.localStorage.getItem("pv_lang") || "tr");
  }
} catch (_err) {}
async function loadParkingZones() {
  if (!parkingZonesList) return;
  try {
    const resp = await fetch("/v1/parking/zones", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const zones = data.zones || [];
    if (parkingZoneSelect) {
      const prev = parkingZoneSelect.value || "MAIN";
      const ids = ["MAIN"];
      zones.forEach((z) => {
        if (z.zone_id && !ids.includes(z.zone_id)) ids.push(z.zone_id);
      });
      parkingZoneSelect.innerHTML = ids
        .map((id) => `<option value="${escapeHtml(id)}">${escapeHtml(id)}</option>`)
        .join("");
      parkingZoneSelect.value = ids.includes(prev) ? prev : "MAIN";
    }
    if (zones.length === 0) {
      parkingZonesList.innerHTML = '<div class="meta">Henüz bölge tanımlanmadı (varsayılan: MAIN).</div>';
      return;
    }
    parkingZonesList.innerHTML = zones
      .map((z) => {
        const pct = Math.min(100, Math.round((Number(z.occupied || 0) / Math.max(1, Number(z.capacity || 1))) * 100));
        return (
          `<div class="zone-bar-row">`
          + `<span><strong>${escapeHtml(z.zone_id)}</strong> (${escapeHtml(z.name)})</span>`
          + `<div class="analytics-bar-track"><div class="analytics-bar-fill" style="width:${pct}%"></div></div>`
          + `<strong>${escapeHtml(z.occupied)} / ${escapeHtml(z.capacity)}</strong>`
          + `</div>`
        );
      })
      .join("");
  } catch (_err) {}
}

if (refreshZonesBtn) refreshZonesBtn.addEventListener("click", loadParkingZones);

if (saveZoneBtn) {
  saveZoneBtn.addEventListener("click", async () => {
    const zoneId = (zoneIdInput ? zoneIdInput.value : "").trim();
    const name = (zoneNameInput ? zoneNameInput.value : "").trim() || zoneId;
    const capacity = Math.max(1, parseInt(zoneCapInput ? zoneCapInput.value : "50", 10) || 50);
    if (!zoneId) return;
    const resp = await fetch("/v1/parking/zones", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ zone_id: zoneId, name, capacity }),
    });
    const data = await resp.json();
    if (zoneStatusMsg) {
      zoneStatusMsg.textContent = resp.ok
        ? `Bölge kaydedildi: ${data.zone_id} (${data.occupied}/${data.capacity})`
        : `Hata: ${data.message || resp.status}`;
    }
    if (resp.ok) {
      if (zoneIdInput) zoneIdInput.value = "";
      if (zoneNameInput) zoneNameInput.value = "";
      showToast("Otopark Bölgesi", `${data.zone_id} kaydedildi`, "ok");
      await loadParkingZones();
    }
  });
}

async function loadVisitorPasses() {
  if (!visitorsList) return;
  try {
    const resp = await fetch("/v1/parking/visitors", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const list = data.visitors || [];
    if (list.length === 0) {
      visitorsList.textContent = "Henüz ziyaretçi kaydı yok.";
      return;
    }
    const canDelete = isAdminUser();
    visitorsList.innerHTML = list
      .map((v) => {
        const safePlate = escapeHtml(v.plate_text);
        const safeCountry = escapeHtml(v.country_code || "TR");
        const safeGuest = escapeHtml(v.guest_name || "Misafir");
        const safeZone = escapeHtml(v.zone_id || "MAIN");
        const delBtn = canDelete
          ? `<button type="button" class="mini-action-btn" data-del-vis-plate="${safePlate}" data-del-vis-country="${safeCountry}">Sil</button>`
          : "";
        return (
          `<div class="audit-item">`
          + `<span><strong>${safePlate}</strong> (${safeGuest}) &middot; ${safeZone} &middot; ${escapeHtml(v.free_minutes)} dk ücretsiz</span>`
          + delBtn
          + `</div>`
        );
      })
      .join("");
  } catch (_err) {}
}

if (refreshVisitorsBtn) refreshVisitorsBtn.addEventListener("click", loadVisitorPasses);

if (addVisitorBtn) {
  addVisitorBtn.addEventListener("click", async () => {
    const plateText = (visitorPlateInput ? visitorPlateInput.value : "").trim();
    const guestName = (visitorNameInput ? visitorNameInput.value : "").trim();
    const zoneId = (visitorZoneInput ? visitorZoneInput.value : "MAIN").trim() || "MAIN";
    const hours = Math.max(1, parseInt(visitorHoursInput ? visitorHoursInput.value : "2", 10) || 2);
    if (plateText.length < 2) return;
    const resp = await fetch("/v1/parking/visitors", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plateText,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        guest_name: guestName,
        zone_id: zoneId,
        valid_until_epoch_ms: Date.now() + hours * 3600000,
        free_minutes: hours * 60,
      }),
    });
    const data = await resp.json();
    if (visitorStatusMsg) {
      visitorStatusMsg.textContent = resp.ok
        ? `Misafir kaydı eklendi: ${data.plate_text} (${hours} saat)`
        : `Hata: ${data.message || resp.status}`;
    }
    if (resp.ok && visitorPlateInput) {
      visitorPlateInput.value = "";
      showToast("Ziyaretçi Ön-Kayıt", `${data.plate_text} eklendi`, "ok");
      await loadVisitorPasses();
    }
  });
}

if (visitorsList) {
  visitorsList.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-del-vis-plate]");
    if (!btn) return;
    const pEnc = encodeURIComponent(btn.dataset.delVisPlate || "");
    const cEnc = encodeURIComponent(btn.dataset.delVisCountry || "TR");
    await fetch(`/v1/parking/visitors?plate_text=${pEnc}&country_code=${cEnc}`, {
      method: "DELETE",
      headers: getApiHeaders(),
    });
    await loadVisitorPasses();
  });
}

document.addEventListener("keydown", (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    if (vehicleProfileModal && currentAuthUser) {
      vehicleProfileModal.classList.remove("hidden");
      if (vehicleProfilePlateInput) vehicleProfilePlateInput.focus();
    }
    return;
  }
  if (event.altKey && event.key.toLowerCase() === "k") {
    event.preventDefault();
    if (currentAuthUser) openCommandPalette();
    return;
  }
  const tagName = event.target && event.target.tagName ? event.target.tagName : "";
  const isTypingField = ["INPUT", "TEXTAREA", "SELECT"].includes(tagName);
  if (!isTypingField && event.key === "?") {
    event.preventDefault();
    if (shortcutsHelpModal && currentAuthUser) {
      shortcutsHelpModal.classList.toggle("hidden");
    }
    return;
  }
  if (event.key !== "Escape") return;
  closeMobileSidebar();
  if (receiptModal) receiptModal.classList.add("hidden");
  if (changePasswordModal) changePasswordModal.classList.add("hidden");
  if (vehicleProfileModal) vehicleProfileModal.classList.add("hidden");
  if (executiveReportModal) executiveReportModal.classList.add("hidden");
  if (incidentPrintModal) incidentPrintModal.classList.add("hidden");
  if (commandPaletteModal) commandPaletteModal.classList.add("hidden");
  if (shortcutsHelpModal) shortcutsHelpModal.classList.add("hidden");
  if (kioskOverlay) kioskOverlay.classList.add("hidden");
});

if (parkingSlotGrid) {
  parkingSlotGrid.addEventListener("click", (event) => {
    const slotBtn = event.target.closest("[data-slot-plate]");
    if (!slotBtn) return;
    const plate = (slotBtn.dataset.slotPlate || "").trim();
    if (!plate || !vehicleProfileModal) return;
    vehicleProfileModal.classList.remove("hidden");
    if (vehicleProfilePlateInput) vehicleProfilePlateInput.value = plate;
    runVehicleProfileLookup(plate);
  });
}

if (kioskModeBtn && kioskOverlay) {
  kioskModeBtn.addEventListener("click", () => {
    refreshKioskView();
    kioskOverlay.classList.remove("hidden");
  });
}

if (exitKioskBtn && kioskOverlay) {
  exitKioskBtn.addEventListener("click", () => {
    kioskOverlay.classList.add("hidden");
  });
}

if (kioskPulseBtn) {
  kioskPulseBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/gate/hardware/pulse", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({}),
    });
    if (resp.ok) {
      showToast("Bariyer Rölesi", "Kiosk üzerinden açılış sinyali gönderildi", "ok");
      await loadGateBridgeStatus();
      refreshKioskView();
    }
  });
}

async function loadPluginsManager() {
  if (!pluginsList || !isAdminUser()) return;
  try {
    const [pluginsResp, logsResp] = await Promise.all([
      fetch("/v1/plugins", { headers: getApiHeaders() }),
      fetch("/v1/plugins/logs?limit=25", { headers: getApiHeaders() }),
    ]);
    if (!pluginsResp.ok) return;
    const pData = await pluginsResp.json();
    const items = pData.plugins || [];
    const activeCount = items.filter((p) => p.enabled).length;
    if (pluginsStatusMsg) {
      pluginsStatusMsg.textContent = `Toplam ${items.length} eklenti (${activeCount} aktif)`;
    }
    pluginsList.innerHTML = items.length === 0
      ? '<div class="meta">Kayıtlı eklenti bulunamadı.</div>'
      : items.map((p) => {
        const safeId = escapeHtml(p.plugin_id);
        const toggleLabel = p.enabled ? "Devre Dışı Bırak" : "Etkinleştir";
        const stateBadge = p.enabled
          ? '<span class="cat-pill cat-allowlist">Aktif</span>'
          : '<span class="cat-pill cat-vip">Pasif</span>';
        const cfgJson = escapeHtml(JSON.stringify(p.config || {}, null, 2));
        return (
          `<div class="plugin-card">`
          + `<div class="plugin-card-head">`
          + `<div><strong>${escapeHtml(p.name)}</strong> <span class="badge">v${escapeHtml(p.version)}</span></div>`
          + `${stateBadge}`
          + `</div>`
          + `<div class="meta">${escapeHtml(p.description)}</div>`
          + `<div class="meta">Çalışma: ${escapeHtml(p.execution_count)} | Durum: ${escapeHtml(p.last_status)}</div>`
          + `<textarea class="plugin-cfg-area" data-plugin-cfg="${safeId}">${cfgJson}</textarea>`
          + `<div class="controls-row" style="margin: 0; justify-content: flex-end;">`
          + `<button type="button" class="secondary" data-test-plugin="${safeId}">Test Et</button>`
          + `<button type="button" class="secondary" data-save-plugin-cfg="${safeId}">Kaydet</button>`
          + `<button type="button" class="primary" data-toggle-plugin="${safeId}" data-toggle-next="${p.enabled ? "false" : "true"}">${toggleLabel}</button>`
          + `</div>`
          + `</div>`
        );
      }).join("");

    if (pluginLogsList && logsResp.ok) {
      const lData = await logsResp.json();
      const logs = lData.logs || [];
      pluginLogsList.innerHTML = logs.length === 0
        ? '<div class="meta">Henüz eklenti çalıştırma kaydı yok.</div>'
        : logs.slice().reverse().map((l) => (
          `<div class="audit-item">`
          + `<span><strong>[${escapeHtml(l.plugin_id)}] ${escapeHtml(l.event_type)}</strong> &middot; ${escapeHtml(l.message)}</span>`
          + `<span class="badge">${l.ok ? "OK" : "HATA"}</span>`
          + `</div>`
        )).join("");
    }
    await loadLoyaltySummary();
    await loadCustomGateRules();
    await loadMaintenanceHistory();
    await loadJobQueue();
  } catch (_err) {}
}

let workerEnabledState = true;

async function loadWorkerStatus() {
  if (!isAdminUser()) return;
  try {
    const resp = await fetch("/v1/admin/worker/status", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const w = await resp.json();
    workerEnabledState = Boolean(w.enabled);
    if (workerStatusBadge) {
      workerStatusBadge.textContent =
        `Worker: ${w.running ? "Çalışıyor" : (w.enabled ? "Bekliyor" : "Duraklatıldı")} (${w.jobs_processed_total || 0} iş)`;
    }
    if (toggleWorkerBtn) {
      toggleWorkerBtn.textContent = w.enabled ? "Worker Duraklat" : "Worker Başlat";
    }
  } catch (_err) {}
}

if (toggleWorkerBtn) {
  toggleWorkerBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/worker/toggle", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ enabled: !workerEnabledState }),
    });
    if (resp.ok) {
      await loadWorkerStatus();
      showToast("Arka Plan Worker", !workerEnabledState ? "Başlatıldı" : "Duraklatıldı", "ok");
    }
  });
}

if (triggerWorkerCycleBtn) {
  triggerWorkerCycleBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/worker/trigger", {
      method: "POST",
      headers: getApiHeaders(),
    });
    if (resp.ok) {
      showToast("Worker Döngüsü", "Anlık tarama tamamlandı", "ok");
      await loadJobQueue();
    }
  });
}

async function loadJobQueue() {
  if (!jobQueueList || !isAdminUser()) return;
  try {
    const resp = await fetch("/v1/admin/jobs?limit=30", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const st = data.stats || {};
    if (jobQueueStatsStrip) {
      jobQueueStatsStrip.textContent =
        `Bekleyen: ${st.pending || 0} · Çalışan: ${st.running || 0} · `
        + `Tamamlanan: ${st.completed || 0} · Hatalı: ${st.failed || 0} · `
        + `Dead-Letter: ${st.dead_letter || 0}`;
    }
    const jobs = data.jobs || [];
    await loadWorkerStatus();
    jobQueueList.innerHTML = jobs.length === 0
      ? '<div class="meta">Kuyrukta iş bulunmuyor.</div>'
      : jobs.map((j) => {
        const badgeCls = j.status === "completed"
          ? "cat-allowlist"
          : (j.status === "dead_letter" || j.status === "failed" ? "cat-denylist" : "cat-vip");
        const retryBtn = (j.status === "failed" || j.status === "dead_letter")
          ? `<button type="button" class="mini-action-btn" data-retry-job="${escapeHtml(j.job_id)}">Tekrar Dene</button>`
          : "";
        return (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(j.job_type)}</strong> (${escapeHtml(j.job_id)})`
          + ` <span class="cat-pill ${badgeCls}">${escapeHtml(j.status)}</span>`
          + ` · Deneme ${escapeHtml(j.attempts)}/${escapeHtml(j.max_attempts)}`
          + `${j.result_summary ? ` · ${escapeHtml(j.result_summary)}` : ""}`
          + `${j.last_error ? ` · Hata: ${escapeHtml(j.last_error)}` : ""}`
          + `</span>`
          + `<div class="movement-actions">${retryBtn}</div>`
          + `</div>`
        );
      }).join("");
  } catch (_err) {}
}

if (enqueueDigestJobBtn) {
  enqueueDigestJobBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/jobs", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ job_type: "audit_digest", payload: { source: "ui" } }),
    });
    if (resp.ok) {
      showToast("İş Kuyruğa Eklendi", "audit_digest işi eklendi", "ok");
      await loadJobQueue();
    }
  });
}

if (processJobsNowBtn) {
  processJobsNowBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/jobs/process", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ limit: 10 }),
    });
    if (resp.ok) {
      const resData = await resp.json();
      showToast("Kuyruk İşlendi", `${resData.count || 0} iş çalıştırıldı`, "ok");
      await loadJobQueue();
    }
  });
}

if (jobQueueList) {
  jobQueueList.addEventListener("click", async (event) => {
    const retryBtn = event.target.closest("[data-retry-job]");
    if (!retryBtn) return;
    const jobId = retryBtn.dataset.retryJob || "";
    const resp = await fetch(`/v1/admin/jobs/${encodeURIComponent(jobId)}/retry`, {
      method: "POST",
      headers: getApiHeaders(),
    });
    if (resp.ok) {
      showToast("İş Yeniden Kuyruğa Alındı", jobId, "ok");
      await loadJobQueue();
    }
  });
}

async function loadLoyaltySummary() {
  if (!loyaltySummaryList || !isAdminUser()) return;
  try {
    const resp = await fetch("/v1/plugins/loyalty/summary", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const recs = data.records || [];
    if (recs.length === 0) {
      loyaltySummaryList.innerHTML = `<div class="meta">Henüz takip edilen giriş yok (VIP eşiği: ${escapeHtml(data.threshold_visits)} giriş).</div>`;
      return;
    }
    loyaltySummaryList.innerHTML = recs.map((r) => (
      `<div class="audit-item">`
      + `<span><strong>${escapeHtml(r.plate_text)}</strong> &middot; ${escapeHtml(r.visits)} / ${escapeHtml(data.threshold_visits)} giriş</span>`
      + `<span class="badge">${r.vip_unlocked ? "Oto-VIP Aktif" : "Birikiyor"}</span>`
      + `</div>`
    )).join("");
  } catch (_err) {}
}

async function openExecutiveReport() {
  if (!executiveReportModal || !executiveReportBody || !isAdminUser()) return;
  executiveReportModal.classList.remove("hidden");
  executiveReportBody.textContent = "Rapor hazırlanıyor...";
  try {
    const resp = await fetch("/v1/reports/executive", { headers: getApiHeaders() });
    const d = await resp.json();
    if (!resp.ok) {
      executiveReportBody.textContent = `Hata: ${d.message || resp.status}`;
      return;
    }
    const ts = new Date(d.generated_epoch_ms).toLocaleString("tr-TR");
    executiveReportBody.innerHTML =
      `<div class="audit-item"><strong>Rapor Tarihi</strong><span>${escapeHtml(ts)}</span></div>`
      + `<div class="audit-item"><strong>Otopark Doluluk</strong><span>${escapeHtml(d.occupancy_count)} / ${escapeHtml(d.capacity)} (%${escapeHtml(d.occupancy_percent)})</span></div>`
      + `<div class="audit-item"><strong>Otopark Geliri</strong><span>${Number(d.total_revenue || 0).toFixed(2)} ${escapeHtml(d.currency)}</span></div>`
      + `<div class="audit-item"><strong>Vardiya Tahsilatı</strong><span>${escapeHtml(d.shifts_count)} vardiya &middot; ${Number(d.shifts_collected_revenue || 0).toFixed(2)} ${escapeHtml(d.currency)}</span></div>`
      + `<div class="audit-item"><strong>Tarama &amp; Denetim</strong><span>${escapeHtml(d.audit_records_count)} kayıt &middot; ${escapeHtml(d.unique_plates_count)} benzersiz plaka</span></div>`
      + `<div class="audit-item"><strong>Abonelik &amp; Oto-VIP</strong><span>${escapeHtml(d.subscriptions_count)} abone &middot; ${escapeHtml(d.loyalty_auto_vip_count)} sadakat VIP</span></div>`
      + `<div class="audit-item"><strong>Watchlist &amp; Anomali</strong><span>${escapeHtml(d.watchlist_entries_count)} watchlist &middot; ${escapeHtml(d.anomaly_rules_count)} kural</span></div>`
      + `<div class="audit-item"><strong>Eklentiler</strong><span>${escapeHtml(d.enabled_plugins_count)} / ${escapeHtml(d.total_plugins_count)} aktif</span></div>`;
  } catch (_err) {
    executiveReportBody.textContent = "Rapor alınırken bağlantı hatası oluştu.";
  }
}

if (openExecutiveReportBtn) {
  openExecutiveReportBtn.addEventListener("click", openExecutiveReport);
}
if (printExecutiveReportBtn) {
  printExecutiveReportBtn.addEventListener("click", () => window.print());
}
if (closeExecutiveReportBtn && executiveReportModal) {
  closeExecutiveReportBtn.addEventListener("click", () => {
    executiveReportModal.classList.add("hidden");
  });
}

if (refreshPluginsBtn) {
  refreshPluginsBtn.addEventListener("click", loadPluginsManager);
}

if (pluginsList) {
  pluginsList.addEventListener("click", async (event) => {
    const testBtn = event.target.closest("[data-test-plugin]");
    if (testBtn) {
      const pluginId = testBtn.dataset.testPlugin || "";
      const resp = await fetch(`/v1/plugins/${encodeURIComponent(pluginId)}/test`, {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ message: "Plate-Vision kanal testi" }),
      });
      const data = await resp.json();
      if (pluginsStatusMsg) {
        pluginsStatusMsg.textContent = resp.ok
          ? `Test [${pluginId}]: ${data.ok ? "OK" : "HATA"} - ${data.message || ""}`
          : `Test hatası: ${data.message || resp.status}`;
      }
      showToast("Eklenti Testi", `${pluginId}: ${data.ok ? "Başarılı" : "Hata"}`, data.ok ? "ok" : "alert");
      await loadPluginsManager();
      return;
    }
    const toggleBtn = event.target.closest("[data-toggle-plugin]");
    if (toggleBtn) {
      const pluginId = toggleBtn.dataset.togglePlugin || "";
      const nextEnabled = toggleBtn.dataset.toggleNext === "true";
      const resp = await fetch(`/v1/plugins/${encodeURIComponent(pluginId)}/toggle`, {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ enabled: nextEnabled }),
      });
      if (resp.ok) {
        showToast("Eklenti", `${pluginId} durumu güncellendi`, "ok");
        await loadPluginsManager();
      }
      return;
    }
    const saveBtn = event.target.closest("[data-save-plugin-cfg]");
    if (saveBtn) {
      const pluginId = saveBtn.dataset.savePluginCfg || "";
      const area = pluginsList.querySelector(`[data-plugin-cfg="${CSS.escape(pluginId)}"]`);
      let parsed = {};
      try {
        parsed = JSON.parse(area ? area.value : "{}");
      } catch (_err) {
        if (pluginsStatusMsg) pluginsStatusMsg.textContent = "Geçersiz JSON yapılandırması.";
        return;
      }
      const resp = await fetch(`/v1/plugins/${encodeURIComponent(pluginId)}/config`, {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ config: parsed }),
      });
      if (resp.ok) {
        showToast("Eklenti Ayarı", `${pluginId} yapılandırması kaydedildi`, "ok");
        await loadPluginsManager();
      }
    }
  });
}

async function runVehicleProfileLookup(plateText) {
  if (!vehicleProfileBody) return;
  const clean = String(plateText || "").trim();
  if (clean.length < 2) {
    vehicleProfileBody.textContent = "Lütfen en az 2 karakterli bir plaka girin.";
    return;
  }
  vehicleProfileBody.textContent = "Sorgulanıyor...";
  const country = countrySelect ? (countrySelect.value || "TR") : "TR";
  try {
    const resp = await fetch(
      `/v1/vehicles/${encodeURIComponent(clean)}/profile?country_code=${encodeURIComponent(country)}`,
      { headers: getApiHeaders() }
    );
    const data = await resp.json();
    if (!resp.ok) {
      vehicleProfileBody.textContent = `Hata: ${data.message || resp.status}`;
      return;
    }
    const wlText = (data.watchlist_matches || []).length
      ? data.watchlist_matches.map((m) => `${m.entry.plate_text} [${m.entry.category}]`).join(", ")
      : "Yok";
    const activeText = data.active_parking
      ? `İçeride (${data.active_parking.zone_id})`
      : "Dışarıda";
    const subText = data.subscription
      ? `${data.subscription.plan_name} (${data.subscription.holder_name || "-"})`
      : "Yok";
    const visText = data.visitor_pass
      ? `${data.visitor_pass.guest_name || "Misafir"} (${data.visitor_pass.free_minutes} dk)`
      : "Yok";
    const tollText = data.toll_account
      ? `${Number(data.toll_account.balance).toFixed(2)} TRY (${data.toll_account.vehicle_class})`
      : "Hesap Yok";
    const ticketsHtml = (data.enforcement_tickets || []).length
      ? data.enforcement_tickets
          .map((t) => `<div class="audit-item"><strong>${escapeHtml(t.violation_type)}</strong><span>${escapeHtml(t.fine_amount)} ${escapeHtml(t.currency)}</span></div>`)
          .join("")
      : '<div class="meta">Kesilmiş ihlal cezası yok.</div>';
    const auditHtml = (data.recent_audit || []).length
      ? data.recent_audit
          .slice(0, 8)
          .map((a) => `<div class="audit-item"><span>${escapeHtml((a.plate_texts || []).join(", ") || "-")}</span><span class="badge">${escapeHtml(new Date(a.timestamp_epoch_ms).toLocaleTimeString("tr-TR"))}</span></div>`)
          .join("")
      : '<div class="meta">Yakın tarama kaydı yok.</div>';
    vehicleProfileBody.innerHTML =
      `<div class="audit-item"><strong>Plaka / Ülke</strong><span>${escapeHtml(data.plate_text)} (${escapeHtml(data.country_code)})</span></div>`
      + `<div class="audit-item"><strong>Otopark Durumu</strong><span>${escapeHtml(activeText)} &middot; Geçmiş: ${escapeHtml(data.closed_parking_count)} çıkış (${Number(data.total_parking_spent || 0).toFixed(2)} TRY)</span></div>`
      + `<div class="audit-item"><strong>Watchlist</strong><span>${escapeHtml(wlText)}</span></div>`
      + `<div class="audit-item"><strong>Abonelik / Misafir</strong><span>Abone: ${escapeHtml(subText)} | Misafir: ${escapeHtml(visText)}</span></div>`
      + `<div class="audit-item"><strong>HGS / Gişe Hesabı</strong><span>${escapeHtml(tollText)}</span></div>`
      + `<div class="audit-item"><strong>Kamera Rotası</strong><span>${escapeHtml(data.journey_sightings_count)} görülme: ${escapeHtml((data.visited_camera_ids || []).join(" -> ") || "-")}</span></div>`
      + `<div style="margin-top:8px;"><strong>İhlal Cezaları (${(data.enforcement_tickets || []).length})</strong>${ticketsHtml}</div>`
      + `<div style="margin-top:8px;"><strong>Son Taramalar</strong>${auditHtml}</div>`;
  } catch (_err) {
    vehicleProfileBody.textContent = "Araç profili alınamadı.";
  }
}

if (globalPlateSearchBtn) {
  globalPlateSearchBtn.addEventListener("click", () => {
    if (vehicleProfileModal) vehicleProfileModal.classList.remove("hidden");
    if (vehicleProfilePlateInput) {
      if (lastDetectedPlate && lastDetectedPlate.plate_text && !vehicleProfilePlateInput.value) {
        vehicleProfilePlateInput.value = lastDetectedPlate.plate_text;
      }
      vehicleProfilePlateInput.focus();
    }
  });
}

if (vehicleProfileSearchBtn) {
  vehicleProfileSearchBtn.addEventListener("click", () => {
    runVehicleProfileLookup(vehicleProfilePlateInput ? vehicleProfilePlateInput.value : "");
  });
}

if (vehicleProfilePlateInput) {
  vehicleProfilePlateInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter") {
      event.preventDefault();
      runVehicleProfileLookup(vehicleProfilePlateInput.value);
    }
  });
}

if (printVehicleProfileBtn) {
  printVehicleProfileBtn.addEventListener("click", () => {
    if (window.print) window.print();
  });
}

if (closeVehicleProfileBtn) {
  closeVehicleProfileBtn.addEventListener("click", () => {
    if (vehicleProfileModal) vehicleProfileModal.classList.add("hidden");
  });
}

async function loadShiftsList() {
  if (!shiftsList) return;
  try {
    const resp = await fetch("/v1/shifts?limit=15", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const list = data.shifts || [];
    if (list.length === 0) {
      shiftsList.textContent = "Henüz vardiya kaydı yok.";
      return;
    }
    shiftsList.innerHTML = list
      .map((s) => {
        const sid = escapeHtml(s.shift_id);
        const op = escapeHtml(s.operator_username);
        const badgeCls = s.is_open ? "cat-allowlist" : "cat-vip";
        const stateTxt = s.is_open ? "Açık" : "Kapalı";
        const actionBtn = s.is_open
          ? `<button type="button" class="mini-action-btn" data-close-shift="${sid}">Kapat &amp; Z-Raporu</button>`
          : `<button type="button" class="mini-action-btn" data-print-shift="${sid}" data-shift-op="${op}" data-shift-rev="${Number(s.collected_revenue || 0).toFixed(2)}" data-shift-drawer="${Number(s.expected_drawer_total || 0).toFixed(2)}" data-shift-entries="${s.entries_count}" data-shift-exits="${s.exits_count}">Z-Raporu</button>`;
        return (
          `<div class="audit-item">`
          + `<span><strong>${sid}</strong> (${op}) <span class="cat-pill ${badgeCls}">${stateTxt}</span>`
          + ` &middot; Tahsilat: ${Number(s.collected_revenue || 0).toFixed(2)} ${escapeHtml(s.currency)}</span>`
          + actionBtn
          + `</div>`
        );
      })
      .join("");
  } catch (_err) {}
}

if (refreshShiftsBtn) refreshShiftsBtn.addEventListener("click", loadShiftsList);

if (openShiftBtn) {
  openShiftBtn.addEventListener("click", async () => {
    const op = (shiftOperatorInput ? shiftOperatorInput.value : "").trim()
      || (currentAuthUser ? currentAuthUser.username : "operator");
    const cash = Math.max(0, Number(shiftOpeningCashInput ? shiftOpeningCashInput.value : 0) || 0);
    const resp = await fetch("/v1/shifts/open", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ operator_username: op, opening_cash: cash }),
    });
    const data = await resp.json();
    if (shiftStatusMsg) {
      shiftStatusMsg.textContent = resp.ok
        ? `Vardiya başlatıldı: ${data.shift_id} (Açılış: ${Number(data.opening_cash).toFixed(2)} ${data.currency})`
        : `Hata: ${data.message || resp.status}`;
    }
    if (resp.ok) showToast("Vardiya Başlatıldı", `${data.shift_id} (${op})`, "ok");
    await loadShiftsList();
  });
}

if (shiftsList) {
  shiftsList.addEventListener("click", async (event) => {
    const closeBtn = event.target.closest("[data-close-shift]");
    if (closeBtn) {
      const sid = closeBtn.dataset.closeShift || "";
      const resp = await fetch(`/v1/shifts/${encodeURIComponent(sid)}/close`, {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({}),
      });
      const data = await resp.json();
      if (!resp.ok) {
        if (shiftStatusMsg) shiftStatusMsg.textContent = `Hata: ${data.message || resp.status}`;
        return;
      }
      if (receiptModal && receiptBody && data.summary_lines) {
        receiptBody.textContent = `=== GÜN SONU Z-RAPORU ===\n${data.summary_lines.join("\n")}`;
        receiptModal.classList.remove("hidden");
      }
      showToast("Z-Raporu Oluşturuldu", `${sid} kapatıldı`, "ok");
      await loadShiftsList();
      return;
    }
    const printBtn = event.target.closest("[data-print-shift]");
    if (printBtn && receiptModal && receiptBody) {
      receiptBody.textContent =
        `=== GÜN SONU Z-RAPORU ===\n`
        + `Vardiya  : ${printBtn.dataset.printShift}\n`
        + `Operatör : ${printBtn.dataset.shiftOp}\n`
        + `Giriş    : ${printBtn.dataset.shiftEntries}\n`
        + `Çıkış    : ${printBtn.dataset.shiftExits}\n`
        + `Tahsilat : ${printBtn.dataset.shiftRev} TRY\n`
        + `Kasa Top.: ${printBtn.dataset.shiftDrawer} TRY`;
      receiptModal.classList.remove("hidden");
    }
  });
}

async function loadAnomalyRules() {
  if (!isAdminUser() || !anomRulesList) return;
  try {
    const resp = await fetch("/v1/alerts/rules", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const rules = data.rules || [];
    if (rules.length === 0) {
      anomRulesList.textContent = "Henüz anomali kuralı yok.";
      return;
    }
    anomRulesList.innerHTML = rules
      .map((r) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(r.rule_id)}</strong> &middot; ${escapeHtml(r.rule_type)} (Eşik: ${escapeHtml(r.threshold_minutes)} dk)</span>`
        + `<button type="button" class="mini-action-btn" data-del-anom-rule="${escapeHtml(r.rule_id)}">Sil</button>`
        + `</div>`
      ))
      .join("");
  } catch (_err) {}
}

if (addAnomRuleBtn) {
  addAnomRuleBtn.addEventListener("click", async () => {
    const ruleId = (anomRuleIdInput ? anomRuleIdInput.value : "").trim();
    const ruleType = anomRuleTypeSelect ? anomRuleTypeSelect.value : "overstay";
    const thresh = Math.max(1, Number(anomThresholdInput ? anomThresholdInput.value : 1440) || 1440);
    if (!ruleId) return;
    const resp = await fetch("/v1/alerts/rules", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        rule_id: ruleId,
        rule_type: ruleType,
        threshold_minutes: thresh,
        window_minutes: thresh,
      }),
    });
    if (resp.ok) {
      showToast("Anomali Kuralı", `${ruleId} kaydedildi`, "ok");
      await loadAnomalyRules();
    }
  });
}

if (anomRulesList) {
  anomRulesList.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-del-anom-rule]");
    if (!btn) return;
    const rid = btn.dataset.delAnomRule || "";
    await fetch(`/v1/alerts/rules/${encodeURIComponent(rid)}`, {
      method: "DELETE",
      headers: getApiHeaders(),
    });
    await loadAnomalyRules();
  });
}

if (evalAnomRulesBtn) {
  evalAnomRulesBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/alerts/evaluate", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({}),
    });
    const data = await resp.json();
    if (!resp.ok || !anomAlertsList) return;
    const alerts = data.alerts || [];
    anomAlertsList.innerHTML = alerts.length === 0
      ? '<div class="meta">Anomali tespit edilmedi.</div>'
      : alerts.map((a) => `<div class="audit-item"><strong>${escapeHtml(a.plate_text)}</strong><span>${escapeHtml(a.summary)}</span></div>`).join("");
    if (alerts.length > 0) showToast("Anomali Tespiti", `${alerts.length} uyarı üretildi`, "warn");
  });
}

async function loadNotificationChannels() {
  if (!isAdminUser() || !notificationsStatusStrip) return;
  try {
    const failedOnly = Boolean(notifFailedOnlyCheck && notifFailedOnlyCheck.checked);
    const resp = await fetch(
      `/v1/admin/notifications/status?limit=25&failed_only=${failedOnly ? "true" : "false"}`,
      { headers: getApiHeaders() }
    );
    if (!resp.ok) return;
    const data = await resp.json();
    const c = data.config || {};
    if (notifTelegramChatInput && c.telegram_chat_id) notifTelegramChatInput.value = c.telegram_chat_id;
    if (notifSmtpHostInput && c.smtp_host) notifSmtpHostInput.value = c.smtp_host;
    if (notifSmtpPortInput && c.smtp_port) notifSmtpPortInput.value = String(c.smtp_port);
    if (notifSmtpUserInput && c.smtp_username) notifSmtpUserInput.value = c.smtp_username;
    if (notifSmtpToInput && c.smtp_to) notifSmtpToInput.value = c.smtp_to;
    if (notifTemplateInput && c.message_template) notifTemplateInput.value = c.message_template;
    notificationsStatusStrip.textContent =
      `Telegram: ${c.telegram_enabled ? "Aktif" : "Pasif"} (Token: ${c.has_telegram_token ? "Kayıtlı" : "Yok"}) · `
      + `SMTP E-posta: ${c.email_enabled ? "Aktif" : "Pasif"} (${c.smtp_to || "-"})`;
    if (notificationsHistoryList) {
      const list = data.deliveries || [];
      notificationsHistoryList.innerHTML = list.length === 0
        ? '<div class="meta">Henüz gönderilen bildirim yok.</div>'
        : list.map((d) => (
          `<div class="audit-item">`
          + `<span><strong>[${escapeHtml(d.channel)}] ${escapeHtml(d.title)}</strong> &middot; ${escapeHtml(d.detail)}</span>`
          + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
          + `<span class="badge">${d.success ? "İletildi" : "Hata"}</span>`
          + (d.success
            ? ""
            : `<button type="button" class="secondary" data-retry-delivery="${escapeHtml(d.delivery_id)}">Tekrar Dene</button>`)
          + `</span>`
          + `</div>`
        )).join("");
    }
  } catch (_err) {}
}

if (notifFailedOnlyCheck) {
  notifFailedOnlyCheck.addEventListener("change", () => {
    loadNotificationChannels();
  });
}

if (notificationsHistoryList) {
  notificationsHistoryList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-retry-delivery]");
    if (!btn) return;
    const deliveryId = btn.getAttribute("data-retry-delivery");
    if (!deliveryId) return;
    const resp = await fetch(`/v1/admin/notifications/retry/${encodeURIComponent(deliveryId)}`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
    });
    if (resp.ok) {
      const res = await resp.json();
      const ok = Boolean(res.delivery && res.delivery.success);
      showToast("Tekrar Gönderim", ok ? "Bildirim tekrar iletildi" : "Tekrar gönderim başarısız", ok ? "ok" : "err");
      await loadNotificationChannels();
    } else {
      showToast("Tekrar Gönderim", "Tekrar gönderim isteği reddedildi", "err");
    }
  });
}

if (saveNotificationsBtn) {
  saveNotificationsBtn.addEventListener("click", async () => {
    const tgToken = (notifTelegramTokenInput ? notifTelegramTokenInput.value : "").trim();
    const tgChat = (notifTelegramChatInput ? notifTelegramChatInput.value : "").trim();
    const smtpHost = (notifSmtpHostInput ? notifSmtpHostInput.value : "").trim();
    const smtpPort = Number(notifSmtpPortInput ? notifSmtpPortInput.value : 587) || 587;
    const smtpUser = (notifSmtpUserInput ? notifSmtpUserInput.value : "").trim();
    const smtpPass = (notifSmtpPassInput ? notifSmtpPassInput.value : "").trim();
    const smtpTo = (notifSmtpToInput ? notifSmtpToInput.value : "").trim();
    const msgTemplate = (notifTemplateInput ? notifTemplateInput.value : "").trim();
    const resp = await fetch("/v1/admin/notifications/config", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        telegram_enabled: Boolean(tgChat && (tgToken || true)),
        telegram_bot_token: tgToken || null,
        telegram_chat_id: tgChat,
        email_enabled: Boolean(smtpHost && smtpTo),
        smtp_host: smtpHost,
        smtp_port: smtpPort,
        smtp_username: smtpUser,
        smtp_password: smtpPass || null,
        smtp_from: smtpUser,
        smtp_to: smtpTo,
        smtp_use_tls: true,
        message_template: msgTemplate || null,
      }),
    });
    if (resp.ok) {
      if (notifTelegramTokenInput) notifTelegramTokenInput.value = "";
      if (notifSmtpPassInput) notifSmtpPassInput.value = "";
      showToast("Bildirim Kanalları", "Telegram & SMTP ayarları kaydedildi", "ok");
      await loadNotificationChannels();
    }
  });
}

if (testNotificationsBtn) {
  testNotificationsBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/notifications/test", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ message: "Plate-Vision panelinden test uyarısı" }),
    });
    if (resp.ok) {
      const d = await resp.json();
      showToast("Test Bildirimi", `${d.sent_count || 0} kanal üzerinden denendi`, "ok");
      await loadNotificationChannels();
    }
  });
}

async function loadUptimeStatus() {
  if (!isAdminUser() || !uptimeStatusStrip) return;
  try {
    const resp = await fetch("/v1/admin/uptime/status", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    uptimeStatusStrip.textContent =
      `Uptime: ${d.uptime_human} | Ping: ${d.total_pings} `
      + `| Keep-Alive: ${d.keepalive_healthy ? "Sağlıklı" : "Gecikmiş"} `
      + `| DB (${d.db_dialect}): ${d.db_ok ? "OK" : "Hata"} (${d.db_latency_ms} ms)`;
    if (uptimeHeartbeatsList) {
      const list = d.recent_heartbeats || [];
      uptimeHeartbeatsList.innerHTML = list.length === 0
        ? '<div class="meta">Henüz heartbeat kaydı yok.</div>'
        : list.slice(0, 15).map((hb) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(hb.path)}</strong> &middot; ${escapeHtml(hb.source)}</span>`
          + `<span class="badge">${escapeHtml(String(hb.status_code))}</span>`
          + `</div>`
        )).join("");
    }
  } catch (_err) {}
}

if (refreshUptimeBtn) {
  refreshUptimeBtn.addEventListener("click", () => {
    loadUptimeStatus();
  });
}

if (probeUptimeBtn) {
  probeUptimeBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/uptime/probe", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
    });
    if (resp.ok) {
      showToast("Uptime Probu", "Anlık sağlık ve DB gecikme testi tamamlandı", "ok");
      await loadUptimeStatus();
    }
  });
}

async function loadCloudOcrStatus() {
  if (!isAdminUser() || !cloudOcrStatusStrip) return;
  try {
    const resp = await fetch("/v1/admin/cloud-ocr/status", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    if (cloudOcrProviderSelect && d.provider) cloudOcrProviderSelect.value = d.provider;
    if (cloudOcrUrlInput && d.endpoint_url) cloudOcrUrlInput.value = d.endpoint_url;
    cloudOcrStatusStrip.textContent =
      `Backend: ${d.inference_backend} | Cloud Aktif: ${d.cloud_active ? "Evet" : "Hayır"} `
      + `| Sağlayıcı: ${d.provider} | API Anahtarı: ${d.has_api_key ? "Kayıtlı" : "Yok"}`;
    if (cloudOcrStatsStrip && d.stats) {
      const s = d.stats;
      cloudOcrStatsStrip.textContent =
        `İstek: ${s.total_requests} | Başarılı: ${s.successful_requests} | Hata: ${s.failed_requests} `
        + `| Plaka: ${s.total_plates_detected} | Ort. Gecikme: ${s.avg_latency_ms} ms`
        + (s.last_error ? ` | Son Hata: ${s.last_error}` : "");
    }
  } catch (_err) {}
}

if (saveCloudOcrBtn) {
  saveCloudOcrBtn.addEventListener("click", async () => {
    const provider = cloudOcrProviderSelect ? cloudOcrProviderSelect.value : "plate_recognizer";
    const endpointUrl = (cloudOcrUrlInput ? cloudOcrUrlInput.value : "").trim();
    const apiKey = (cloudOcrApiKeyInput ? cloudOcrApiKeyInput.value : "").trim();
    const resp = await fetch("/v1/admin/cloud-ocr/config", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        provider,
        endpoint_url: endpointUrl || null,
        api_key: apiKey || null,
        activate_backend: true,
      }),
    });
    if (resp.ok) {
      if (cloudOcrApiKeyInput) cloudOcrApiKeyInput.value = "";
      showToast("Bulut OCR", "Cloud OCR ayarları kaydedildi", "ok");
      await loadCloudOcrStatus();
    } else {
      showToast("Bulut OCR", "Ayarlar kaydedilemedi", "err");
    }
  });
}

if (testCloudOcrBtn) {
  testCloudOcrBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/cloud-ocr/test", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
    });
    if (resp.ok) {
      const payload = await resp.json();
      const res = payload.result || {};
      showToast(
        "Bulut OCR Testi",
        res.detail || (res.ok ? "Bağlantı başarılı" : "Bağlantı hatası"),
        res.ok ? "ok" : "err"
      );
      await loadCloudOcrStatus();
    } else {
      showToast("Bulut OCR Testi", "Test isteği başarısız oldu", "err");
    }
  });
}

async function loadGateBridgeStatus() {
  if (!ledDisplayPanel) return;
  try {
    const resp = await fetch("/v1/gate/hardware/status?limit=10", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const led = data.led || {};
    if (ledBoardLine1) ledBoardLine1.textContent = led.line_1 || "PLATE-VISION KAPISI";
    if (ledBoardLine2) ledBoardLine2.textContent = led.line_2 || "ARAÇ BEKLENİYOR";
    if (barrierArmIndicator) {
      barrierArmIndicator.textContent = led.barrier_open ? "BARİYER AÇIK" : "BARİYER KAPALI";
    }
    ledDisplayPanel.className = `led-board led-${led.color || "amber"}`;
    const cfg = data.config || {};
    if (gateRelayUrlInput && cfg.relay_url) gateRelayUrlInput.value = cfg.relay_url;
    if (gateDryRunCheck && typeof cfg.dry_run === "boolean") gateDryRunCheck.checked = cfg.dry_run;
    if (gateBridgeHistoryList) {
      const hist = data.history || [];
      gateBridgeHistoryList.innerHTML = hist.length === 0
        ? '<div class="meta">Henüz röle tetiklemesi yok.</div>'
        : hist.map((h) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(h.plate_text || "MANUEL")}</strong> &middot; ${escapeHtml(h.action)} (${escapeHtml(h.reason)})</span>`
          + `<span class="badge">${h.dry_run ? "Dry-Run" : (h.delivered ? "İletildi" : "Hata")}</span>`
          + `</div>`
        )).join("");
    }
  } catch (_err) {}
}

if (gatePulseBtn) {
  gatePulseBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/gate/hardware/pulse", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({}),
    });
    if (resp.ok) {
      showToast("Bariyer Rölesi", "Manuel açılış sinyali gönderildi", "ok");
      await loadGateBridgeStatus();
    }
  });
}

if (saveGateBridgeBtn) {
  saveGateBridgeBtn.addEventListener("click", async () => {
    const relayUrl = (gateRelayUrlInput ? gateRelayUrlInput.value : "").trim() || null;
    const dryRun = gateDryRunCheck ? Boolean(gateDryRunCheck.checked) : true;
    const resp = await fetch("/v1/gate/hardware/config", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ relay_url: relayUrl, dry_run: dryRun }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showToast("Röle Hatası", data.message || String(resp.status), "warn");
      return;
    }
    showToast("Röle Ayarı Kaydedildi", dryRun ? "Simülasyon modu" : String(relayUrl), "ok");
    await loadGateBridgeStatus();
  });
}

async function loadSystemDiagnostics() {
  if (!isAdminUser() || !diagnosticsSummaryStrip || !diagnosticsDetailsList) return;
  try {
    const resp = await fetch("/v1/admin/diagnostics", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    diagnosticsSummaryStrip.textContent =
      `Backend: ${d.inference_backend} | Aktif Otopark: ${d.active_parking_sessions} `
      + `| Kamera: ${d.registered_cameras} | Watchlist: ${d.watchlist_entries} `
      + `| Olay: ${d.realtime_events_total}`;
    const dbs = d.databases || [];
    diagnosticsDetailsList.innerHTML = dbs.length === 0
      ? '<div class="meta">Yapılandırılmış SQLite dosyası yok (In-Memory mod).</div>'
      : dbs.map((db) => {
        const tables = Object.entries(db.table_counts || {})
          .map(([t, c]) => `${escapeHtml(t)}: ${escapeHtml(c)}`)
          .join(", ") || "Tablo yok";
        return (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(db.name)}</strong> (${escapeHtml(db.size_bytes)} B) &middot; ${tables}</span>`
          + `<span class="badge">${db.exists ? "Hazır" : "Yok"}</span>`
          + `</div>`
        );
      }).join("");
    if (dbEngineStatusStrip) {
      const dbResp = await fetch("/v1/admin/db/status", { headers: getApiHeaders() });
      if (dbResp.ok) {
        const dbSt = await dbResp.json();
        const h = dbSt.health || {};
        const m = dbSt.migrations || {};
        dbEngineStatusStrip.textContent =
          `DB Motoru: ${h.dialect} | Mod: ${h.wal_mode} | Bütünlük: ${h.integrity_ok ? "OK" : "HATA"} `
          + `| Şema Sürümü: ${m.current_version} (${m.applied_count} migrasyon)`;
      }
    }
    await loadDbSnapshots();
  } catch (_err) {}
}

async function loadDbSnapshots() {
  if (!isAdminUser() || !dbSnapshotsList) return;
  try {
    const resp = await fetch("/v1/admin/db/snapshots", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const snaps = await resp.json();
    dbSnapshotsList.innerHTML = snaps.length === 0
      ? '<div class="meta">Henüz snapshot oluşturulmadı.</div>'
      : snaps.map((s) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(s.snapshot_name)}</strong> (${escapeHtml(s.db_name)}) · ${escapeHtml(s.size_bytes)} B</span>`
        + `<button type="button" class="mini-action-btn" data-restore-snapshot="${escapeHtml(s.snapshot_name)}" data-restore-db="${escapeHtml(s.db_name)}">Geri Yükle</button>`
        + `</div>`
      )).join("");
  } catch (_err) {}
}

if (runDbIntegrityBtn) {
  runDbIntegrityBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/db/integrity", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const report = await resp.json();
    if (dbIntegrityStatusStrip) {
      dbIntegrityStatusStrip.textContent =
        `Bütünlük Sonucu: ${report.all_ok ? "TÜMÜ OK" : "BOZULMA TESPİT EDİLDİ"} (${(report.items || []).length} dosya kontrol edildi)`;
    }
  });
}

if (createDbSnapshotBtn) {
  createDbSnapshotBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/db/snapshots", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ db_name: "domain", max_snapshots: 5 }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showToast("Snapshot Hatası", data.message || String(resp.status), "warn");
      return;
    }
    showToast("Snapshot Oluşturuldu", data.snapshot_name, "ok");
    await loadDbSnapshots();
  });
}

if (dbSnapshotsList) {
  dbSnapshotsList.addEventListener("click", async (event) => {
    const restoreBtn = event.target.closest("[data-restore-snapshot]");
    if (!restoreBtn) return;
    const snapshotName = restoreBtn.dataset.restoreSnapshot || "";
    const dbName = restoreBtn.dataset.restoreDb || "domain";
    const resp = await fetch("/v1/admin/db/restore", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ db_name: dbName, snapshot_name: snapshotName }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      showToast("Geri Yükleme Hatası", data.message || String(resp.status), "warn");
      return;
    }
    showToast("Geri Yükleme Tamamlandı", `${snapshotName} (${data.restored_bytes} B)`, "ok");
    await loadSystemDiagnostics();
  });
}

if (refreshDiagnosticsBtn) refreshDiagnosticsBtn.addEventListener("click", loadSystemDiagnostics);

if (downloadBackupZipBtn) {
  downloadBackupZipBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/backup.zip", { headers: getApiHeaders() });
    if (!resp.ok) {
      showToast("Yedekleme Hatası", `HTTP ${resp.status}`, "warn");
      return;
    }
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "plate_vision_backup.zip";
    a.click();
    URL.revokeObjectURL(url);
    showToast("SQLite Yedeği Hazır", "plate_vision_backup.zip indirildi", "ok");
  });
}

function loadOperatorAutomationPrefs() {
  try {
    if (!window.localStorage) return;
    if (opAutoCopyCheck) opAutoCopyCheck.checked = window.localStorage.getItem("pv_op_auto_copy") === "1";
    if (opSpeechTtsCheck) opSpeechTtsCheck.checked = window.localStorage.getItem("pv_op_speech_tts") === "1";
    if (opAutoPrefillGateCheck) {
      opAutoPrefillGateCheck.checked = window.localStorage.getItem("pv_op_auto_gate") === "1";
    }
  } catch (_err) {}
}

function saveOperatorAutomationPrefs() {
  try {
    if (!window.localStorage) return;
    if (opAutoCopyCheck) {
      window.localStorage.setItem("pv_op_auto_copy", opAutoCopyCheck.checked ? "1" : "0");
    }
    if (opSpeechTtsCheck) {
      window.localStorage.setItem("pv_op_speech_tts", opSpeechTtsCheck.checked ? "1" : "0");
    }
    if (opAutoPrefillGateCheck) {
      window.localStorage.setItem("pv_op_auto_gate", opAutoPrefillGateCheck.checked ? "1" : "0");
    }
    if (opAutomationStatus) {
      opAutomationStatus.textContent = "Otomasyon tercihleri güncellendi.";
    }
  } catch (_err) {}
}

function applyOperatorScanAutomations(plateObj) {
  if (!plateObj || !plateObj.plate_text) return;
  const plateTxt = String(plateObj.plate_text).trim();
  if (!plateTxt) return;
  if (opAutoPrefillGateCheck && opAutoPrefillGateCheck.checked && parkingPlateInput) {
    parkingPlateInput.value = plateTxt;
  }
  if (opAutoCopyCheck && opAutoCopyCheck.checked && navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(plateTxt).catch(() => {});
  }
  if (opSpeechTtsCheck && opSpeechTtsCheck.checked && typeof window.speechSynthesis !== "undefined") {
    try {
      const utt = new SpeechSynthesisUtterance(plateTxt.split("").join(" "));
      utt.lang = "tr-TR";
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(utt);
    } catch (_err) {}
  }
}

async function loadOperatorPlugins() {
  if (!operatorPluginsList) return;
  try {
    const resp = await fetch("/v1/operator/plugins", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const items = data.plugins || [];
    operatorPluginsList.innerHTML = items.length === 0
      ? '<div class="meta">Operatör eklentisi bulunamadı.</div>'
      : items.map((p) => {
        const safeId = escapeHtml(p.plugin_id);
        return (
          `<div class="plugin-card">`
          + `<div class="plugin-card-head">`
          + `<strong>${escapeHtml(p.name)}</strong>`
          + `<span class="badge">${escapeHtml(p.category)}</span>`
          + `</div>`
          + `<div class="meta">${escapeHtml(p.description)}</div>`
          + `<div class="meta">${escapeHtml(p.input_hint)}</div>`
          + `<div class="controls-row" style="margin: 0; justify-content: flex-end;">`
          + `<button type="button" class="primary" data-run-op-plugin="${safeId}">Çalıştır</button>`
          + `</div>`
          + `</div>`
        );
      }).join("");
  } catch (_err) {}
}

async function runOperatorPluginById(pluginId) {
  if (!operatorPluginResult) return;
  const plateVal = opPluginPlateInput ? opPluginPlateInput.value.trim() : "";
  const minsVal = opPluginMinutesInput ? Number(opPluginMinutesInput.value || 60) : 60;
  const country = countrySelect ? (countrySelect.value || "TR") : "TR";
  operatorPluginResult.textContent = "Eklenti çalıştırılıyor...";
  const resp = await fetch(`/v1/operator/plugins/${encodeURIComponent(pluginId)}/run`, {
    method: "POST",
    headers: getApiHeaders({ "Content-Type": "application/json" }),
    body: JSON.stringify({
      plate_text: plateVal,
      country_code: country,
      duration_minutes: Math.max(0, minsVal),
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    operatorPluginResult.textContent = `Hata: ${data.message || resp.status}`;
    return;
  }
  operatorPluginResult.innerHTML =
    `<strong>[${escapeHtml(data.badge)}] ${escapeHtml(data.headline)}</strong> &mdash; ${escapeHtml(data.summary)}`;
  showToast("Operatör Eklentisi", data.headline, "ok");
}

async function loadOperatorNotes() {
  if (!operatorNotesList) return;
  try {
    const resp = await fetch("/v1/operator/notes?limit=25", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const notes = data.notes || [];
    operatorNotesList.innerHTML = notes.length === 0
      ? '<div class="meta">Henüz vardiya notu eklenmedi.</div>'
      : notes.map((n) => {
        const cls = n.priority === "urgent" ? "cat-stolen" : "cat-allowlist";
        const platePart = n.plate_text ? ` [${escapeHtml(n.plate_text)}]` : "";
        return (
          `<div class="audit-item">`
          + `<span><span class="cat-pill ${cls}">${escapeHtml(n.priority)}</span> `
          + `<strong>${escapeHtml(n.author)}${platePart}</strong>: ${escapeHtml(n.content)}</span>`
          + `<button type="button" class="mini-action-btn" data-del-op-note="${escapeHtml(n.note_id)}">Sil</button>`
          + `</div>`
        );
      }).join("");
  } catch (_err) {}
}

async function loadOperatorHub() {
  loadOperatorAutomationPrefs();
  await Promise.all([
    loadOperatorPlugins(),
    loadOperatorNotes(),
    loadShiftPerformance(),
    loadValetTickets(),
    loadFavoritePlates(),
    loadIncidentsList(),
  ]);
}

if (refreshOpPluginsBtn) refreshOpPluginsBtn.addEventListener("click", loadOperatorPlugins);
if (refreshOpNotesBtn) refreshOpNotesBtn.addEventListener("click", loadOperatorNotes);
if (opAutoCopyCheck) opAutoCopyCheck.addEventListener("change", saveOperatorAutomationPrefs);
if (opSpeechTtsCheck) opSpeechTtsCheck.addEventListener("change", saveOperatorAutomationPrefs);
if (opAutoPrefillGateCheck) opAutoPrefillGateCheck.addEventListener("change", saveOperatorAutomationPrefs);

if (operatorPluginsList) {
  operatorPluginsList.addEventListener("click", (event) => {
    const runBtn = event.target.closest("[data-run-op-plugin]");
    if (runBtn) {
      runOperatorPluginById(runBtn.dataset.runOpPlugin || "");
    }
  });
}

if (addOpNoteBtn) {
  addOpNoteBtn.addEventListener("click", async () => {
    const content = opNoteContentInput ? opNoteContentInput.value.trim() : "";
    if (!content) return;
    const plate = opNotePlateInput ? opNotePlateInput.value.trim() : "";
    const priority = opNotePrioritySelect ? opNotePrioritySelect.value : "normal";
    const author = (currentAuthUser && currentAuthUser.username) || "operator";
    const resp = await fetch("/v1/operator/notes", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ author, plate_text: plate, priority, content }),
    });
    if (resp.ok) {
      if (opNoteContentInput) opNoteContentInput.value = "";
      if (opNotePlateInput) opNotePlateInput.value = "";
      showToast("Vardiya Notu", "Not kaydedildi", "ok");
      await loadOperatorNotes();
    }
  });
}

if (operatorNotesList) {
  operatorNotesList.addEventListener("click", async (event) => {
    const delBtn = event.target.closest("[data-del-op-note]");
    if (!delBtn) return;
    const noteId = delBtn.dataset.delOpNote || "";
    const resp = await fetch(`/v1/operator/notes/${encodeURIComponent(noteId)}`, {
      method: "DELETE",
      headers: getApiHeaders(),
    });
    if (resp.ok) {
      await loadOperatorNotes();
    }
  });
}

if (opQuickWatchlistBtn) {
  opQuickWatchlistBtn.addEventListener("click", async () => {
    const plate = opQuickCheckPlateInput ? opQuickCheckPlateInput.value.trim() : "";
    if (plate.length < 2) {
      if (opQuickCheckResult) opQuickCheckResult.textContent = "En az 2 karakterli plaka girin.";
      return;
    }
    const country = countrySelect ? (countrySelect.value || "TR") : "TR";
    const resp = await fetch("/v1/watchlist/check", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ plate_text: plate, country_code: country }),
    });
    const d = await resp.json();
    if (!resp.ok) {
      if (opQuickCheckResult) opQuickCheckResult.textContent = `Hata: ${d.message || resp.status}`;
      return;
    }
    const matches = d.matches || [];
    if (opQuickCheckResult) {
      opQuickCheckResult.textContent = matches.length === 0
        ? `${d.normalized_plate}: Watchlist eşleşmesi yok (Temiz)`
        : `ALARM (${matches.map((m) => m.entry.category).join(", ")}): ${d.normalized_plate}`;
    }
  });
}

if (opQuickValidateBtn) {
  opQuickValidateBtn.addEventListener("click", async () => {
    const plate = opQuickCheckPlateInput ? opQuickCheckPlateInput.value.trim() : "";
    if (!plate) return;
    const country = countrySelect ? (countrySelect.value || "TR") : "TR";
    const resp = await fetch("/v1/profiles/validate", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ plate_text: plate, country_code: country }),
    });
    const d = await resp.json();
    if (opQuickCheckResult && resp.ok) {
      opQuickCheckResult.textContent = `${d.corrected_text} (${d.country_code}) | Format: ${d.is_valid_format ? "GEÇERLİ" : "GEÇERSİZ"}`;
    }
  });
}

if (opQuickDetectCountryBtn) {
  opQuickDetectCountryBtn.addEventListener("click", async () => {
    const plate = opQuickCheckPlateInput ? opQuickCheckPlateInput.value.trim() : "";
    if (!plate) return;
    const resp = await fetch("/v1/profiles/detect", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ plate_text: plate }),
    });
    const d = await resp.json();
    if (opQuickCheckResult && resp.ok) {
      opQuickCheckResult.textContent = `Algılanan Ülke: ${d.country_code} | Plaka: ${d.corrected_text}`;
    }
  });
}

loadOperatorAutomationPrefs();

async function loadRecentTickets() {
  if (!recentTicketsList) return;
  try {
    const resp = await fetch("/v1/parking/tickets?limit=15", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const items = data.tickets || [];
    recentTicketsList.innerHTML = items.length === 0
      ? '<div class="meta">Henüz bilet kaydı yok.</div>'
      : items.map((t) => {
        const safeCode = escapeHtml(t.ticket_code);
        const stCls = t.status === "active" ? "cat-allowlist" : "cat-vip";
        return (
          `<div class="audit-item">`
          + `<span><strong>${safeCode}</strong> &middot; ${escapeHtml(t.plate_text)} `
          + `<span class="cat-pill ${stCls}">${escapeHtml(t.status)}</span></span>`
          + `<button type="button" class="mini-action-btn" data-inspect-ticket="${safeCode}">QR</button>`
          + `</div>`
        );
      }).join("");
  } catch (_err) {}
}

async function inspectParkingTicket(ticketCode) {
  const clean = String(ticketCode || "").trim();
  if (!clean || !ticketQrPreview) return;
  if (ticketLookupInput) ticketLookupInput.value = clean;
  const resp = await fetch(`/v1/parking/tickets/${encodeURIComponent(clean)}`, {
    headers: getApiHeaders(),
  });
  const d = await resp.json();
  if (!resp.ok) {
    ticketQrPreview.textContent = `Hata: ${d.message || resp.status}`;
    return;
  }
  const t = d.ticket;
  ticketQrPreview.innerHTML =
    `<div style="flex-shrink:0;">${d.qr_svg || ""}</div>`
    + `<div><strong>${escapeHtml(t.ticket_code)}</strong><div class="meta">`
    + `Plaka: ${escapeHtml(t.plate_text)} (${escapeHtml(t.zone_id)}) &middot; Durum: ${escapeHtml(t.status)}</div></div>`;
}

if (refreshTicketsBtn) refreshTicketsBtn.addEventListener("click", loadRecentTickets);

if (ticketLookupBtn) {
  ticketLookupBtn.addEventListener("click", () => {
    inspectParkingTicket(ticketLookupInput ? ticketLookupInput.value : "");
  });
}

if (recentTicketsList) {
  recentTicketsList.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-inspect-ticket]");
    if (btn) inspectParkingTicket(btn.dataset.inspectTicket || "");
  });
}

if (ticketCheckoutBtn) {
  ticketCheckoutBtn.addEventListener("click", async () => {
    const code = ticketLookupInput ? ticketLookupInput.value.trim() : "";
    if (!code) {
      if (ticketQrPreview) ticketQrPreview.textContent = "Lütfen bir bilet kodu girin.";
      return;
    }
    const resp = await fetch(`/v1/parking/tickets/${encodeURIComponent(code)}/checkout`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ timestamp_ms: Date.now() }),
    });
    const d = await resp.json();
    if (!resp.ok) {
      if (ticketQrPreview) ticketQrPreview.textContent = `Hata: ${d.message || resp.status}`;
      return;
    }
    const t = d.ticket;
    showToast("QR Bilet Çıkışı", `${t.plate_text}: ${Number(t.fee_amount || 0).toFixed(2)} ${t.currency}`, "ok");
    await inspectParkingTicket(t.ticket_code);
    await loadRecentTickets();
    await loadParkingStatus();
    if (d.decision && d.decision.session) {
      openParkingReceipt(
        d.decision.session.session_id,
        d.decision.session.plate_text,
        Number(d.decision.session.duration_minutes || 0).toFixed(1),
        Number(d.decision.session.fee_amount || 0).toFixed(2),
        d.decision.session.currency || "TRY",
        d.qr_svg || "",
      );
    }
  });
}

setInterval(updateLiveDateBadge, 30000);
setInterval(updateHeroSystemClock, 1000);

async function loadShiftPerformance() {
  if (!myShiftPerfStrip || !shiftPerfLeaderboard) return;
  try {
    const resp = await fetch("/v1/shifts/performance", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    const myName = (currentAuthUser && currentAuthUser.username) || "operator";
    const ops = d.operators || [];
    const mine = ops.find((o) => o.operator_username === myName);
    if (mine) {
      myShiftPerfStrip.textContent =
        `Kullanıcı: ${mine.operator_username} | Vardiya: ${mine.shifts_count} (Açık: ${mine.open_shifts_count}) `
        + `| Giriş/Çıkış: ${mine.entries_count}/${mine.exits_count} `
        + `| Tahsilat: ${Number(mine.total_collected_revenue || 0).toFixed(2)} ${mine.currency}`;
    } else {
      myShiftPerfStrip.textContent =
        `Toplam Vardiya: ${d.total_shifts} | İçerideki Araç: ${d.active_parking_count} `
        + `| Otopark Geliri: ${Number(d.total_parking_revenue || 0).toFixed(2)} ${d.currency}`;
    }
    shiftPerfLeaderboard.innerHTML = ops.length === 0
      ? '<div class="meta">Henüz vardiya performans kaydı yok.</div>'
      : ops.map((o) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(o.operator_username)}</strong> &middot; ${escapeHtml(o.shifts_count)} vardiya `
        + `(${escapeHtml(o.entries_count)}G / ${escapeHtml(o.exits_count)}Ç)</span>`
        + `<span class="badge">${Number(o.total_collected_revenue || 0).toFixed(2)} ${escapeHtml(o.currency)}</span>`
        + `</div>`
      )).join("");
  } catch (_err) {}
}

if (refreshShiftPerfBtn) refreshShiftPerfBtn.addEventListener("click", loadShiftPerformance);

async function loadCustomGateRules() {
  if (!customRulesList || !isAdminUser()) return;
  try {
    const resp = await fetch("/v1/plugins/rules", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const rules = data.rules || [];
    customRulesList.innerHTML = rules.length === 0
      ? '<div class="meta">Henüz özel IFTTT kuralı tanımlanmadı.</div>'
      : rules.map((r) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(r.name)}</strong> (${escapeHtml(r.condition_type)}=${escapeHtml(r.condition_value)} &rarr; ${escapeHtml(r.action_type)})</span>`
        + `<button type="button" class="mini-action-btn" data-del-custom-rule="${escapeHtml(r.rule_id)}">Sil</button>`
        + `</div>`
      )).join("");
  } catch (_err) {}
}

if (addCustomRuleBtn) {
  addCustomRuleBtn.addEventListener("click", async () => {
    const name = customRuleNameInput ? customRuleNameInput.value.trim() : "";
    const val = customRuleValueInput ? customRuleValueInput.value.trim() : "";
    if (!name || !val) return;
    const resp = await fetch("/v1/plugins/rules", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        name,
        condition_type: customRuleCondSelect ? customRuleCondSelect.value : "country_not_in",
        condition_value: val,
        action_type: customRuleActionSelect ? customRuleActionSelect.value : "create_urgent_note",
        enabled: true,
      }),
    });
    if (resp.ok) {
      if (customRuleNameInput) customRuleNameInput.value = "";
      showToast("IFTTT Kuralı", "Dinamik bariyer kuralı eklendi", "ok");
      await loadCustomGateRules();
    }
  });
}

if (customRulesList) {
  customRulesList.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-del-custom-rule]");
    if (!btn) return;
    const rid = btn.dataset.delCustomRule || "";
    const resp = await fetch(`/v1/plugins/rules/${encodeURIComponent(rid)}`, {
      method: "DELETE",
      headers: getApiHeaders(),
    });
    if (resp.ok) await loadCustomGateRules();
  });
}

async function loadMaintenanceHistory() {
  if (!maintenanceHistoryList || !isAdminUser()) return;
  try {
    const resp = await fetch("/v1/plugins/maintenance/history?limit=15", {
      headers: getApiHeaders(),
    });
    if (!resp.ok) return;
    const data = await resp.json();
    const runs = data.runs || [];
    maintenanceHistoryList.innerHTML = runs.length === 0
      ? '<div class="meta">Henüz bakım &amp; özet çalıştırılmadı.</div>'
      : runs.map((r) => (
        `<div class="audit-item">`
        + `<span><strong>[${escapeHtml(r.run_id)}]</strong> ${escapeHtml(r.digest_message)}</span>`
        + `<span class="badge">${escapeHtml((r.dispatched_channels || []).join(",") || "yerel")}</span>`
        + `</div>`
      )).join("");
  } catch (_err) {}
}

if (runMaintenanceNowBtn) {
  runMaintenanceNowBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/plugins/maintenance/run", {
      method: "POST",
      headers: getApiHeaders(),
    });
    const d = await resp.json();
    if (resp.ok) {
      showToast("Bakım & Özet", `${d.purged_reservations} rezervasyon temizlendi`, "ok");
      await loadMaintenanceHistory();
      await loadPluginsManager();
    }
  });
}

async function loadValetTickets() {
  if (!valetTicketsList) return;
  try {
    const resp = await fetch("/v1/valet/tickets?limit=30", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const items = data.tickets || [];
    valetTicketsList.innerHTML = items.length === 0
      ? '<div class="meta">Henüz vale kaydı yok.</div>'
      : items.map((v) => {
        const vid = escapeHtml(v.valet_id);
        const actions = v.status === "delivered"
          ? '<span class="badge">Teslim Edildi</span>'
          : (
            `<div class="movement-actions">`
            + (v.status === "parked"
              ? `<button type="button" class="mini-action-btn" data-valet-req="${vid}">Aracı Çağır</button>`
              : "")
            + `<button type="button" class="mini-action-btn" data-valet-deliver="${vid}">Teslim Et</button>`
            + `</div>`
          );
        return (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(v.plate_text)}</strong> &middot; Anahtar: ${escapeHtml(v.key_slot)} `
          + `(${escapeHtml(v.park_spot)}) &middot; ${escapeHtml(v.status)}</span>`
          + actions
          + `</div>`
        );
      }).join("");
  } catch (_err) {}
}

if (refreshValetBtn) refreshValetBtn.addEventListener("click", loadValetTickets);

if (valetCheckInBtn) {
  valetCheckInBtn.addEventListener("click", async () => {
    const plate = valetPlateInput ? valetPlateInput.value.trim() : "";
    if (plate.length < 2) return;
    const resp = await fetch("/v1/valet/check-in", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plate,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        key_slot: valetKeySlotInput ? (valetKeySlotInput.value.trim() || "K-01") : "K-01",
        park_spot: valetSpotInput ? (valetSpotInput.value.trim() || "V-01") : "V-01",
        driver_name: (valetDriverInput && valetDriverInput.value.trim()) || "Valet Staff",
      }),
    });
    if (resp.ok) {
      if (valetPlateInput) valetPlateInput.value = "";
      showToast("Vale", "Anahtar teslim alındı", "ok");
      await loadValetTickets();
    }
  });
}

if (valetTicketsList) {
  valetTicketsList.addEventListener("click", async (event) => {
    const reqBtn = event.target.closest("[data-valet-req]");
    if (reqBtn) {
      const vid = reqBtn.dataset.valetReq || "";
      const resp = await fetch(`/v1/valet/${encodeURIComponent(vid)}/request`, {
        method: "POST",
        headers: getApiHeaders(),
      });
      if (resp.ok) await loadValetTickets();
      return;
    }
    const delivBtn = event.target.closest("[data-valet-deliver]");
    if (delivBtn) {
      const vid = delivBtn.dataset.valetDeliver || "";
      const resp = await fetch(`/v1/valet/${encodeURIComponent(vid)}/deliver`, {
        method: "POST",
        headers: getApiHeaders(),
      });
      if (resp.ok) await loadValetTickets();
    }
  });
}

async function loadFavoritePlates() {
  try {
    const resp = await fetch("/v1/operator/favorites", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const items = data.favorites || [];
    if (parkingFavoritesStrip) {
      parkingFavoritesStrip.innerHTML = items.map((f) => (
        `<button type="button" class="fav-chip-btn" data-fav-pick-plate="${escapeHtml(f.plate_text)}">`
        + `${escapeHtml(f.plate_text)} (${escapeHtml(f.label)})`
        + `</button>`
      )).join("");
    }
    if (favoritePlatesList) {
      favoritePlatesList.innerHTML = items.length === 0
        ? '<div class="meta">Henüz sık kullanılan plaka eklenmedi.</div>'
        : items.map((f) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(f.plate_text)}</strong> &middot; ${escapeHtml(f.label)}</span>`
          + `<button type="button" class="mini-action-btn" data-del-fav-plate="${escapeHtml(f.plate_text)}">Sil</button>`
          + `</div>`
        )).join("");
    }
  } catch (_err) {}
}

if (addFavPlateBtn) {
  addFavPlateBtn.addEventListener("click", async () => {
    const plate = favPlateInput ? favPlateInput.value.trim() : "";
    if (plate.length < 2) return;
    const label = favLabelInput ? favLabelInput.value.trim() : "";
    const resp = await fetch("/v1/operator/favorites", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plate,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        label,
        default_zone: "MAIN",
      }),
    });
    if (resp.ok) {
      if (favPlateInput) favPlateInput.value = "";
      if (favLabelInput) favLabelInput.value = "";
      showToast("Favori Plaka", "Hızlı erişim kısayolu kaydedildi", "ok");
      await loadFavoritePlates();
    }
  });
}

if (favoritePlatesList) {
  favoritePlatesList.addEventListener("click", async (event) => {
    const delBtn = event.target.closest("[data-del-fav-plate]");
    if (!delBtn) return;
    const plate = delBtn.dataset.delFavPlate || "";
    const resp = await fetch(`/v1/operator/favorites/${encodeURIComponent(plate)}`, {
      method: "DELETE",
      headers: getApiHeaders(),
    });
    if (resp.ok) await loadFavoritePlates();
  });
}

if (parkingFavoritesStrip) {
  parkingFavoritesStrip.addEventListener("click", (event) => {
    const chip = event.target.closest("[data-fav-pick-plate]");
    if (!chip) return;
    const plate = chip.dataset.favPickPlate || "";
    if (parkingPlateInput) {
      parkingPlateInput.value = plate;
      parkingPlateInput.focus();
    }
  });
}

async function loadIncidentsList() {
  if (!incidentsList) return;
  try {
    const resp = await fetch("/v1/incidents?limit=30", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const items = data.incidents || [];
    latestIncidentsCache = {};
    items.forEach((inc) => {
      latestIncidentsCache[inc.incident_id] = inc;
    });
    incidentsList.innerHTML = items.length === 0
      ? '<div class="meta">Henüz güvenlik olay tutanağı yok.</div>'
      : items.map((inc) => {
        const iid = escapeHtml(inc.incident_id);
        const sevCls = inc.severity === "critical" || inc.severity === "high" ? "cat-stolen" : "cat-vip";
        const resolveBtn = inc.status === "open"
          ? `<button type="button" class="mini-action-btn" data-resolve-inc="${iid}">Kapat</button>`
          : '<span class="badge">Kapalı</span>';
        return (
          `<div class="audit-item">`
          + `<span><span class="cat-pill ${sevCls}">${escapeHtml(inc.severity)}</span> `
          + `<strong>${iid}</strong> (${escapeHtml(inc.plate_text || "-")}) &middot; ${escapeHtml(inc.description)}</span>`
          + `<div class="movement-actions">${resolveBtn}`
          + `<button type="button" class="mini-action-btn" data-print-inc="${iid}">Tutanak</button></div>`
          + `</div>`
        );
      }).join("");
  } catch (_err) {}
}

if (refreshIncidentsBtn) refreshIncidentsBtn.addEventListener("click", loadIncidentsList);

if (createIncidentBtn) {
  createIncidentBtn.addEventListener("click", async () => {
    const desc = incDescInput ? incDescInput.value.trim() : "";
    if (!desc) return;
    const resp = await fetch("/v1/incidents", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: incPlateInput ? incPlateInput.value.trim() : "",
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        category: incCategoryInput ? (incCategoryInput.value.trim() || "gate_incident") : "gate_incident",
        severity: incSeveritySelect ? incSeveritySelect.value : "medium",
        reported_by: (currentAuthUser && currentAuthUser.username) || "operator",
        description: desc,
      }),
    });
    if (resp.ok) {
      if (incDescInput) incDescInput.value = "";
      showToast("Güvenlik Tutanağı", "Olay kaydı oluşturuldu", "warn");
      await loadIncidentsList();
    }
  });
}

if (incidentsList) {
  incidentsList.addEventListener("click", async (event) => {
    const resBtn = event.target.closest("[data-resolve-inc]");
    if (resBtn) {
      const iid = resBtn.dataset.resolveInc || "";
      const resp = await fetch(`/v1/incidents/${encodeURIComponent(iid)}/resolve`, {
        method: "POST",
        headers: getApiHeaders({ "Content-Type": "application/json" }),
        body: JSON.stringify({ resolution_note: "Operatör tarafından kapatıldı" }),
      });
      if (resp.ok) await loadIncidentsList();
      return;
    }
    const prBtn = event.target.closest("[data-print-inc]");
    if (prBtn && incidentPrintModal && incidentPrintBody) {
      const inc = latestIncidentsCache[prBtn.dataset.printInc || ""];
      if (!inc) return;
      incidentPrintBody.textContent =
        `Tutanak ID : ${inc.incident_id}\n`
        + `Tarih      : ${new Date(inc.created_epoch_ms).toLocaleString("tr-TR")}\n`
        + `Plaka      : ${inc.plate_text || "-"} (${inc.country_code})\n`
        + `Önem       : ${inc.severity.toUpperCase()} | Durum: ${inc.status}\n`
        + `Kategori   : ${inc.category}\n`
        + `Bildiren   : ${inc.reported_by}\n`
        + `Açıklama   : ${inc.description}\n`
        + (inc.resolution_note ? `Sonuç      : ${inc.resolution_note}\n` : "");
      incidentPrintModal.classList.remove("hidden");
    }
  });
}

if (printIncidentBtn) {
  printIncidentBtn.addEventListener("click", () => {
    if (window.print) window.print();
  });
}
if (closeIncidentModalBtn && incidentPrintModal) {
  closeIncidentModalBtn.addEventListener("click", () => {
    incidentPrintModal.classList.add("hidden");
  });
}

async function loadCameraWall() {
  if (!cameraWallGrid) return;
  try {
    const resp = await fetch("/v1/cameras/wall", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const tiles = (data.tiles || []).slice(0, 4);
    cameraWallGrid.innerHTML = tiles.length === 0
      ? '<div class="meta">İzleme duvarı için kamera ekleyin.</div>'
      : tiles.map((t) => {
        const cls = t.tamper_alert ? "cctv-monitor alert" : "cctv-monitor";
        const plateTxt = t.last_plate ? escapeHtml(t.last_plate) : "-- BEKLENİYOR --";
        const actionTxt = t.last_action ? `Bariyer: ${escapeHtml(t.last_action)}` : "Hazır";
        const healthTxt = t.tamper_alert ? "SABOTAJ UYARISI" : escapeHtml(t.gate_direction);
        return (
          `<div class="${cls}">`
          + `<div class="cctv-monitor-head">`
          + `<span><i class="cctv-rec-dot"></i><strong>${escapeHtml(t.name)}</strong></span>`
          + `<span class="badge">${healthTxt}</span>`
          + `</div>`
          + `<div class="cctv-plate-strip">${plateTxt}</div>`
          + `<div class="controls-row" style="margin: 0; justify-content: space-between;">`
          + `<span class="meta">${actionTxt}</span>`
          + `<button type="button" class="mini-action-btn" data-wall-pulse="${escapeHtml(t.camera_id)}">Bariyer Aç</button>`
          + `</div>`
          + `</div>`
        );
      }).join("");
  } catch (_err) {}
}

if (toggleCameraWallBtn && cameraWallCard) {
  toggleCameraWallBtn.addEventListener("click", async () => {
    const isHidden = cameraWallCard.classList.toggle("hidden");
    toggleCameraWallBtn.textContent = isHidden ? "2x2 CCTV Duvarı" : "Duvarı Gizle";
    if (!isHidden) await loadCameraWall();
  });
}

if (cameraWallGrid) {
  cameraWallGrid.addEventListener("click", async (event) => {
    const pulseBtn = event.target.closest("[data-wall-pulse]");
    if (!pulseBtn) return;
    const camId = pulseBtn.dataset.wallPulse || "";
    const resp = await fetch("/v1/gate/hardware/pulse", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ line_1: `KAMERA ${camId}`, line_2: "MANUEL BARİYER" }),
    });
    if (resp.ok) {
      showToast("CCTV Duvarı", `${camId} bariyeri tetiklendi`, "ok");
    }
  });
}

async function loadParkingReservations() {
  try {
    const resp = await fetch("/v1/parking/reservations", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const data = await resp.json();
    const items = data.reservations || [];
    const slotMap = {};
    items.forEach((r) => {
      if (r.slot_code) slotMap[r.slot_code] = r;
    });
    latestReservedSlotMap = slotMap;
    renderParkingSlotGrid(latestActiveSessionsCache, 24);
    if (!reservationsList) return;
    reservationsList.innerHTML = items.length === 0
      ? '<div class="meta">Henüz aktif rezervasyon yok.</div>'
      : items.map((r) => {
        const rid = escapeHtml(r.reservation_id);
        return (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(r.plate_text)}</strong> &middot; ${escapeHtml(r.slot_code)} (${escapeHtml(r.zone_id)})</span>`
          + `<button type="button" class="mini-action-btn" data-cancel-res="${rid}">İptal</button>`
          + `</div>`
        );
      }).join("");
  } catch (_err) {}
}

if (refreshReservationsBtn) refreshReservationsBtn.addEventListener("click", loadParkingReservations);

if (createReservationBtn) {
  createReservationBtn.addEventListener("click", async () => {
    const plate = resPlateInput ? resPlateInput.value.trim() : "";
    if (plate.length < 2) {
      if (reservationStatusMsg) reservationStatusMsg.textContent = "Lütfen en az 2 karakterli plaka girin.";
      return;
    }
    const resp = await fetch("/v1/parking/reservations", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: plate,
        country_code: countrySelect ? (countrySelect.value || "TR") : "TR",
        slot_code: resSlotInput ? (resSlotInput.value.trim() || "A-01") : "A-01",
        zone_id: resZoneInput ? (resZoneInput.value.trim() || "MAIN") : "MAIN",
        duration_hours: Math.max(1, Number(resHoursInput ? resHoursInput.value : 4)),
      }),
    });
    const d = await resp.json();
    if (!resp.ok) {
      if (reservationStatusMsg) reservationStatusMsg.textContent = `Hata: ${d.message || resp.status}`;
      return;
    }
    if (resPlateInput) resPlateInput.value = "";
    if (reservationStatusMsg) {
      reservationStatusMsg.textContent = `Rezerve edildi: ${d.plate_text} -> ${d.slot_code}`;
    }
    showToast("Slot Rezerve Edildi", `${d.plate_text} (${d.slot_code})`, "ok");
    await loadParkingReservations();
  });
}

if (reservationsList) {
  reservationsList.addEventListener("click", async (event) => {
    const btn = event.target.closest("[data-cancel-res]");
    if (!btn) return;
    const rid = btn.dataset.cancelRes || "";
    const resp = await fetch(`/v1/parking/reservations/${encodeURIComponent(rid)}`, {
      method: "DELETE",
      headers: getApiHeaders(),
    });
    if (resp.ok) {
      await loadParkingReservations();
    }
  });
}

function buildPaletteActions() {
  const items = [];
  const adminOk = isAdminUser();
  sidebarLinks.forEach((btn) => {
    if (btn.dataset.roleOnly === "admin" && !adminOk) return;
    const labelEl = btn.querySelector("span");
    const label = (labelEl ? labelEl.textContent : btn.dataset.title || btn.dataset.nav || "").trim();
    if (!label) return;
    items.push({
      label: `Sayfa: ${label}`,
      hint: btn.dataset.nav || "view",
      run: () => switchWorkspaceView(
        btn.dataset.nav,
        btn.dataset.view,
        btn.dataset.tab,
        btn.dataset.title,
      ),
    });
  });
  items.push({
    label: "Eylem: Güvenlik Kulübesi Kiosk Modunu Aç",
    hint: "kiosk",
    run: () => { if (kioskModeBtn) kioskModeBtn.click(); },
  });
  items.push({
    label: "Eylem: Açık / Koyu Tema Değiştir",
    hint: "tema",
    run: () => { if (themeToggleBtn) themeToggleBtn.click(); },
  });
  items.push({
    label: "Eylem: Araç 360° Plaka Profili Ara (Ctrl+K)",
    hint: "profil",
    run: () => { if (globalPlateSearchBtn) globalPlateSearchBtn.click(); },
  });
  items.push({
    label: "Eylem: Klavye Kısayollarını Göster (?)",
    hint: "yardım",
    run: () => { if (shortcutsHelpModal) shortcutsHelpModal.classList.remove("hidden"); },
  });
  return items;
}

function renderPaletteResults(queryText) {
  if (!commandPaletteList) return;
  const q = String(queryText || "").trim().toLowerCase();
  const all = buildPaletteActions();
  paletteFilteredActions = q
    ? all.filter((a) => a.label.toLowerCase().includes(q) || a.hint.toLowerCase().includes(q))
    : all;
  if (paletteSelectedIdx >= paletteFilteredActions.length) {
    paletteSelectedIdx = 0;
  }
  commandPaletteList.innerHTML = paletteFilteredActions.length === 0
    ? '<div class="meta">Eşleşen komut bulunamadı.</div>'
    : paletteFilteredActions.map((a, idx) => {
      const selCls = idx === paletteSelectedIdx ? " selected" : "";
      return (
        `<button type="button" class="command-palette-item${selCls}" data-cmd-idx="${idx}">`
        + `<span>${escapeHtml(a.label)}</span>`
        + `<span class="badge">${escapeHtml(a.hint)}</span>`
        + `</button>`
      );
    }).join("");
}

function openCommandPalette() {
  if (!commandPaletteModal) return;
  paletteSelectedIdx = 0;
  if (commandPaletteInput) commandPaletteInput.value = "";
  renderPaletteResults("");
  commandPaletteModal.classList.remove("hidden");
  if (commandPaletteInput) commandPaletteInput.focus();
}

function executePaletteAction(index) {
  const chosen = paletteFilteredActions[index];
  if (!chosen) return;
  if (commandPaletteModal) commandPaletteModal.classList.add("hidden");
  chosen.run();
}

if (commandPaletteBtn) {
  commandPaletteBtn.addEventListener("click", openCommandPalette);
}
if (closeCommandPaletteBtn && commandPaletteModal) {
  closeCommandPaletteBtn.addEventListener("click", () => commandPaletteModal.classList.add("hidden"));
}
if (commandPaletteInput) {
  commandPaletteInput.addEventListener("input", () => {
    paletteSelectedIdx = 0;
    renderPaletteResults(commandPaletteInput.value);
  });
  commandPaletteInput.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (paletteFilteredActions.length > 0) {
        paletteSelectedIdx = (paletteSelectedIdx + 1) % paletteFilteredActions.length;
        renderPaletteResults(commandPaletteInput.value);
      }
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      if (paletteFilteredActions.length > 0) {
        paletteSelectedIdx = (paletteSelectedIdx - 1 + paletteFilteredActions.length) % paletteFilteredActions.length;
        renderPaletteResults(commandPaletteInput.value);
      }
    } else if (event.key === "Enter") {
      event.preventDefault();
      executePaletteAction(paletteSelectedIdx);
    }
  });
}
if (commandPaletteList) {
  commandPaletteList.addEventListener("click", (event) => {
    const btn = event.target.closest("[data-cmd-idx]");
    if (!btn) return;
    executePaletteAction(Number(btn.dataset.cmdIdx || 0));
  });
}

if (shortcutsHelpBtn && shortcutsHelpModal) {
  shortcutsHelpBtn.addEventListener("click", () => {
    if (quickSettingsPopover) quickSettingsPopover.classList.add("hidden");
    shortcutsHelpModal.classList.remove("hidden");
  });
}
if (closeShortcutsHelpBtn && shortcutsHelpModal) {
  closeShortcutsHelpBtn.addEventListener("click", () => shortcutsHelpModal.classList.add("hidden"));
}

checkReadiness();
bootstrapAuthSession();

const slotMapFloorFilter = document.getElementById("slotMapFloorFilter");
const slotMapFindInput = document.getElementById("slotMapFindInput");
const slotMapFindBtn = document.getElementById("slotMapFindBtn");
const slotMapRefreshBtn = document.getElementById("slotMapRefreshBtn");
const slotMapSummaryStrip = document.getElementById("slotMapSummaryStrip");
const slotMapGrid = document.getElementById("slotMapGrid");
const slotMapSelectedLabel = document.getElementById("slotMapSelectedLabel");
const slotMapPlateInput = document.getElementById("slotMapPlateInput");
const slotMapAssignStatusSelect = document.getElementById("slotMapAssignStatusSelect");
const slotMapAssignBtn = document.getElementById("slotMapAssignBtn");
const slotMapReleaseBtn = document.getElementById("slotMapReleaseBtn");
const slotMapMaintenanceBtn = document.getElementById("slotMapMaintenanceBtn");
let selectedSlotId = "";
let highlightedSlotIds = new Set();

async function loadSlotMap() {
  if (!slotMapGrid || !slotMapSummaryStrip) return;
  try {
    const floor = slotMapFloorFilter ? slotMapFloorFilter.value : "";
    const qs = floor ? `?floor=${encodeURIComponent(floor)}` : "";
    const resp = await fetch(`/v1/facility/slots${qs}`, { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    const pct = Math.round((d.occupancy_rate || 0) * 100);
    slotMapSummaryStrip.textContent =
      `Toplam: ${d.total_slots} | Boş: ${d.available_count} | Dolu: ${d.occupied_count} `
      + `| Rezerve: ${d.reserved_count} | EV: ${d.ev_charging_count} `
      + `| Bakım: ${d.maintenance_count} | Doluluk: %${pct}`;
    const slots = d.slots || [];
    slotMapGrid.innerHTML = slots.map((s) => {
      const selClass = s.slot_id === selectedSlotId ? " slot-selected" : "";
      const hiClass = highlightedSlotIds.has(s.slot_id) ? " slot-highlighted" : "";
      return `<button type="button" class="slot-tile slot-${escapeHtml(s.status)}${selClass}${hiClass}" data-slot-id="${escapeHtml(s.slot_id)}">`
        + `<span class="slot-id">${escapeHtml(s.slot_id)}</span>`
        + `<span class="slot-meta">${escapeHtml(s.floor)} · ${escapeHtml(s.category.toUpperCase())}</span>`
        + `<span class="slot-plate">${escapeHtml(s.plate_text || "-")}</span>`
        + `</button>`;
    }).join("");
  } catch (_err) {}
}

if (slotMapGrid) {
  slotMapGrid.addEventListener("click", (ev) => {
    const tile = ev.target.closest("button[data-slot-id]");
    if (!tile) return;
    selectedSlotId = tile.getAttribute("data-slot-id") || "";
    if (slotMapSelectedLabel) slotMapSelectedLabel.textContent = `Seçili: ${selectedSlotId || "-"}`;
    loadSlotMap();
  });
}
if (slotMapFloorFilter) slotMapFloorFilter.addEventListener("change", () => loadSlotMap());
if (slotMapRefreshBtn) slotMapRefreshBtn.addEventListener("click", () => {
  highlightedSlotIds = new Set();
  loadSlotMap();
});
if (slotMapFindBtn) {
  slotMapFindBtn.addEventListener("click", async () => {
    const q = (slotMapFindInput ? slotMapFindInput.value : "").trim();
    if (!q) {
      highlightedSlotIds = new Set();
      loadSlotMap();
      return;
    }
    const resp = await fetch(`/v1/facility/slots/find?plate=${encodeURIComponent(q)}`, { headers: getApiHeaders() });
    if (resp.ok) {
      const d = await resp.json();
      highlightedSlotIds = new Set((d.matches || []).map((m) => m.slot_id));
      showToast("Araç Arama", `${d.count || 0} park yeri bulundu`, d.count > 0 ? "ok" : "warn");
      loadSlotMap();
    }
  });
}
if (slotMapAssignBtn) {
  slotMapAssignBtn.addEventListener("click", async () => {
    if (!selectedSlotId) { showToast("Park Haritası", "Önce bir park cebi seçin", "warn"); return; }
    const plate = (slotMapPlateInput ? slotMapPlateInput.value : "").trim();
    const status = slotMapAssignStatusSelect ? slotMapAssignStatusSelect.value : "occupied";
    const resp = await fetch(`/v1/facility/slots/${encodeURIComponent(selectedSlotId)}/assign`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ plate_text: plate, status }),
    });
    if (resp.ok) {
      showToast("Park Haritası", `${selectedSlotId} güncellendi`, "ok");
      loadSlotMap();
    } else {
      showToast("Park Haritası", "Atama başarısız (plaka/bakım kontrol edin)", "err");
    }
  });
}
if (slotMapReleaseBtn) {
  slotMapReleaseBtn.addEventListener("click", async () => {
    if (!selectedSlotId) return;
    const resp = await fetch(`/v1/facility/slots/${encodeURIComponent(selectedSlotId)}/release`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
    });
    if (resp.ok) {
      showToast("Park Haritası", `${selectedSlotId} boşaltıldı`, "ok");
      loadSlotMap();
    }
  });
}
if (slotMapMaintenanceBtn) {
  slotMapMaintenanceBtn.addEventListener("click", async () => {
    if (!selectedSlotId) return;
    const resp = await fetch(`/v1/admin/facility/slots/${encodeURIComponent(selectedSlotId)}/status`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ status: "maintenance", plate_text: "" }),
    });
    if (resp.ok) {
      showToast("Park Haritası", `${selectedSlotId} bakıma alındı`, "ok");
      loadSlotMap();
    }
  });
}

const evRefreshBtn = document.getElementById("evRefreshBtn");
const evSummaryStrip = document.getElementById("evSummaryStrip");
const evChargersGrid = document.getElementById("evChargersGrid");
const evChargerSelect = document.getElementById("evChargerSelect");
const evPlateInput = document.getElementById("evPlateInput");
const evStartSessionBtn = document.getElementById("evStartSessionBtn");
const evSessionsList = document.getElementById("evSessionsList");

async function loadEvStation() {
  if (!evChargersGrid || !evSummaryStrip) return;
  try {
    const resp = await fetch("/v1/facility/ev/status?limit=30", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    evSummaryStrip.textContent =
      `Ünite: ${d.total_chargers} | Boş: ${d.available_chargers} | Şarjda: ${d.charging_chargers} `
      + `| Arıza: ${d.fault_chargers} | Toplam Enerji: ${d.total_kwh_delivered} kWh | Gelir: ${d.total_revenue} TRY`;
    evChargersGrid.innerHTML = (d.chargers || []).map((c) => {
      const cls = c.status === "available" ? "slot-available" : (c.status === "charging" ? "slot-ev_charging" : "slot-maintenance");
      return `<div class="slot-tile ${cls}">`
        + `<span class="slot-id">${escapeHtml(c.charger_id)}</span>`
        + `<span class="slot-meta">${escapeHtml(c.charger_type)} · ${c.rate_per_kwh} TRY/kWh</span>`
        + `<span class="slot-plate">${escapeHtml(c.current_plate || c.status)}</span>`
        + `</div>`;
    }).join("");
    if (evSessionsList) {
      const list = d.sessions || [];
      evSessionsList.innerHTML = list.length === 0
        ? '<div class="meta">Henüz şarj oturumu yok.</div>'
        : list.map((s) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(s.charger_id)} · ${escapeHtml(s.plate_text)}</strong> `
          + `(${s.kwh_delivered} kWh · ${s.total_cost} TRY)</span>`
          + (s.status === "active"
            ? `<button type="button" class="secondary" data-ev-stop="${escapeHtml(s.session_id)}">Bitir &amp; Faturala</button>`
            : `<span class="badge">Tamamlandı</span>`)
          + `</div>`
        )).join("");
    }
  } catch (_err) {}
}

if (evRefreshBtn) evRefreshBtn.addEventListener("click", () => loadEvStation());
if (evStartSessionBtn) {
  evStartSessionBtn.addEventListener("click", async () => {
    const cid = evChargerSelect ? evChargerSelect.value : "EV-01";
    const plate = (evPlateInput ? evPlateInput.value : "").trim();
    const resp = await fetch("/v1/facility/ev/sessions/start", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ charger_id: cid, plate_text: plate }),
    });
    if (resp.ok) {
      showToast("EV Şarj", `${cid} için oturum başlatıldı`, "ok");
      if (evPlateInput) evPlateInput.value = "";
      loadEvStation();
    } else {
      showToast("EV Şarj", "Oturum başlatılamadı", "err");
    }
  });
}
if (evSessionsList) {
  evSessionsList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-ev-stop]");
    if (!btn) return;
    const sid = btn.getAttribute("data-ev-stop");
    if (!sid) return;
    const resp = await fetch(`/v1/facility/ev/sessions/${encodeURIComponent(sid)}/stop`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ kwh_delivered: 25.0, idle_minutes: 0.0 }),
    });
    if (resp.ok) {
      const done = await resp.json();
      showToast("EV Fatura", `Toplam: ${done.total_cost} TRY`, "ok");
      loadEvStation();
    }
  });
}

const washRefreshBtn = document.getElementById("washRefreshBtn");
const washSummaryStrip = document.getElementById("washSummaryStrip");
const washPlateInput = document.getElementById("washPlateInput");
const washPackageSelect = document.getElementById("washPackageSelect");
const washNotesInput = document.getElementById("washNotesInput");
const createWashOrderBtn = document.getElementById("createWashOrderBtn");
const washOrdersList = document.getElementById("washOrdersList");

function nextWashStage(status) {
  if (status === "queued") return { next: "washing", label: "Yıkamaya Al" };
  if (status === "washing") return { next: "drying", label: "Kurulamaya Al" };
  if (status === "drying") return { next: "ready", label: "Hazır Yap" };
  if (status === "ready") return { next: "delivered", label: "Teslim Et" };
  return null;
}

async function loadCarWashQueue() {
  if (!washOrdersList || !washSummaryStrip) return;
  try {
    const resp = await fetch("/v1/facility/wash/orders?limit=50", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    washSummaryStrip.textContent =
      `Sırada: ${d.queued_count} | İşlemde: ${d.in_progress_count} | Hazır: ${d.ready_count} `
      + `| Teslim: ${d.delivered_count} | Gelir: ${d.total_revenue} TRY`;
    const list = d.orders || [];
    washOrdersList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz yıkama siparişi yok.</div>'
      : list.map((o) => {
        const nxt = nextWashStage(o.status);
        return `<div class="audit-item">`
          + `<span><strong>${escapeHtml(o.plate_text)}</strong> · ${escapeHtml(o.package_label)} (${o.price} TRY)</span>`
          + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
          + `<span class="badge">${escapeHtml(o.status)}</span>`
          + (nxt ? `<button type="button" class="secondary" data-wash-id="${escapeHtml(o.order_id)}" data-wash-next="${nxt.next}">${nxt.label}</button>` : "")
          + `</span></div>`;
      }).join("");
  } catch (_err) {}
}

if (washRefreshBtn) washRefreshBtn.addEventListener("click", () => loadCarWashQueue());
if (createWashOrderBtn) {
  createWashOrderBtn.addEventListener("click", async () => {
    const plate = (washPlateInput ? washPlateInput.value : "").trim();
    const pkg = washPackageSelect ? washPackageSelect.value : "interior_exterior";
    const notes = (washNotesInput ? washNotesInput.value : "").trim();
    const resp = await fetch("/v1/facility/wash/orders", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ plate_text: plate, package_code: pkg, notes }),
    });
    if (resp.ok) {
      showToast("Araç Yıkama", "Sipariş kuyruğa eklendi", "ok");
      if (washPlateInput) washPlateInput.value = "";
      if (washNotesInput) washNotesInput.value = "";
      loadCarWashQueue();
    } else {
      showToast("Araç Yıkama", "Sipariş oluşturulamadı", "err");
    }
  });
}
if (washOrdersList) {
  washOrdersList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-wash-id]");
    if (!btn) return;
    const oid = btn.getAttribute("data-wash-id");
    const nxt = btn.getAttribute("data-wash-next");
    if (!oid || !nxt) return;
    const resp = await fetch(`/v1/facility/wash/orders/${encodeURIComponent(oid)}/status`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ status: nxt }),
    });
    if (resp.ok) {
      showToast("Araç Yıkama", `Durum güncellendi: ${nxt}`, "ok");
      loadCarWashQueue();
    }
  });
}

const vouchersRefreshBtn = document.getElementById("vouchersRefreshBtn");
const vouchersSummaryStrip = document.getElementById("vouchersSummaryStrip");
const voucherRedeemCodeInput = document.getElementById("voucherRedeemCodeInput");
const voucherRedeemPlateInput = document.getElementById("voucherRedeemPlateInput");
const voucherRedeemAmountInput = document.getElementById("voucherRedeemAmountInput");
const redeemVoucherBtn = document.getElementById("redeemVoucherBtn");
const voucherCodeInput = document.getElementById("voucherCodeInput");
const voucherPartnerInput = document.getElementById("voucherPartnerInput");
const voucherTypeSelect = document.getElementById("voucherTypeSelect");
const voucherValueInput = document.getElementById("voucherValueInput");
const voucherMaxUsesInput = document.getElementById("voucherMaxUsesInput");
const createVoucherBtn = document.getElementById("createVoucherBtn");
const vouchersList = document.getElementById("vouchersList");
const voucherRedemptionsList = document.getElementById("voucherRedemptionsList");

async function loadVouchers() {
  if (!vouchersSummaryStrip) return;
  try {
    const resp = await fetch("/v1/facility/vouchers?limit=30", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    vouchersSummaryStrip.textContent =
      `Kupon: ${d.total_vouchers} | Aktif: ${d.active_vouchers} `
      + `| Kullanım: ${d.total_redemptions} | Toplam İndirim: ${d.total_discount_given} TRY`;
    if (vouchersList) {
      const list = d.vouchers || [];
      vouchersList.innerHTML = list.length === 0
        ? '<div class="meta">Henüz kupon yok.</div>'
        : list.map((v) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(v.code)}</strong> · ${escapeHtml(v.partner_name)} (${v.used_count}/${v.max_uses})</span>`
          + `<span class="badge">${v.active ? "Aktif" : "Pasif"}</span>`
          + `</div>`
        )).join("");
    }
    if (voucherRedemptionsList) {
      const rlist = d.redemptions || [];
      voucherRedemptionsList.innerHTML = rlist.length === 0
        ? '<div class="meta">Henüz kullanım yok.</div>'
        : rlist.map((r) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(r.plate_text)}</strong> · ${escapeHtml(r.code)}</span>`
          + `<span class="badge">-${r.discount_amount} TRY</span>`
          + `</div>`
        )).join("");
    }
  } catch (_err) {}
}

if (vouchersRefreshBtn) vouchersRefreshBtn.addEventListener("click", () => loadVouchers());
if (redeemVoucherBtn) {
  redeemVoucherBtn.addEventListener("click", async () => {
    const code = (voucherRedeemCodeInput ? voucherRedeemCodeInput.value : "").trim();
    const plate = (voucherRedeemPlateInput ? voucherRedeemPlateInput.value : "").trim();
    const baseAmt = Number(voucherRedeemAmountInput ? voucherRedeemAmountInput.value : 0) || 0;
    const resp = await fetch("/v1/facility/vouchers/redeem", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ code, plate_text: plate, base_amount: baseAmt }),
    });
    if (resp.ok) {
      const r = await resp.json();
      showToast("Kupon Uygulandı", `İndirim: ${r.discount_amount} TRY · Kalan: ${r.final_amount} TRY`, "ok");
      loadVouchers();
    } else {
      showToast("Kupon Hatası", "Kod geçersiz, pasif veya kotası dolmuş", "err");
    }
  });
}
if (createVoucherBtn) {
  createVoucherBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/facility/vouchers", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        code: (voucherCodeInput ? voucherCodeInput.value : "").trim(),
        partner_name: (voucherPartnerInput ? voucherPartnerInput.value : "").trim(),
        discount_type: voucherTypeSelect ? voucherTypeSelect.value : "free_hours",
        discount_value: Number(voucherValueInput ? voucherValueInput.value : 1) || 1,
        max_uses: Number(voucherMaxUsesInput ? voucherMaxUsesInput.value : 100) || 100,
      }),
    });
    if (resp.ok) {
      showToast("Kupon", "Yeni kupon tanımlandı", "ok");
      if (voucherCodeInput) voucherCodeInput.value = "";
      if (voucherPartnerInput) voucherPartnerInput.value = "";
      loadVouchers();
    } else {
      showToast("Kupon", "Kupon oluşturulamadı", "err");
    }
  });
}

const emergencyGlobalBanner = document.getElementById("emergencyGlobalBanner");
const emergencyRefreshBtn = document.getElementById("emergencyRefreshBtn");
const emergencyStatusStrip = document.getElementById("emergencyStatusStrip");
const emergencyReasonSelect = document.getElementById("emergencyReasonSelect");
const emergencyNoteInput = document.getElementById("emergencyNoteInput");
const activateEmergencyBtn = document.getElementById("activateEmergencyBtn");
const deactivateEmergencyBtn = document.getElementById("deactivateEmergencyBtn");
const emergencyHistoryList = document.getElementById("emergencyHistoryList");

async function loadEmergencyStatus() {
  try {
    const resp = await fetch("/v1/facility/emergency/status?limit=30", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    if (emergencyGlobalBanner) {
      if (d.active) {
        emergencyGlobalBanner.textContent = d.banner_message || "ACİL TAHLİYE MODU AKTİF";
        emergencyGlobalBanner.classList.remove("hidden");
      } else {
        emergencyGlobalBanner.classList.add("hidden");
      }
    }
    if (emergencyStatusStrip) {
      emergencyStatusStrip.textContent = d.active
        ? `DURUM: ACİL TAHLİYE (${d.reason || "-"}) | Bariyerler Açık | Ücret Sıfırlandı | Başlatan: ${d.triggered_by || "-"}`
        : "DURUM: Normal İşletim — Tüm bariyer ve ücret kuralları aktif.";
    }
    if (emergencyHistoryList) {
      const list = d.history || [];
      emergencyHistoryList.innerHTML = list.length === 0
        ? '<div class="meta">Henüz acil durum kaydı yok.</div>'
        : list.map((h) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(h.action.toUpperCase())}</strong> · ${escapeHtml(h.reason)} (${escapeHtml(h.triggered_by)}) ${escapeHtml(h.note || "")}</span>`
          + `<span class="badge">${h.action === "activate" ? "Aktif" : "Normal"}</span>`
          + `</div>`
        )).join("");
    }
  } catch (_err) {}
}

if (emergencyRefreshBtn) emergencyRefreshBtn.addEventListener("click", () => loadEmergencyStatus());
if (activateEmergencyBtn) {
  activateEmergencyBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/facility/emergency/activate", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        reason: emergencyReasonSelect ? emergencyReasonSelect.value : "fire",
        triggered_by: (currentAuthUser && currentAuthUser.username) ? currentAuthUser.username : "admin",
        note: (emergencyNoteInput ? emergencyNoteInput.value : "").trim(),
      }),
    });
    if (resp.ok) {
      showToast("Acil Durum", "Tahliye modu aktif edildi — bariyerler açıldı", "err");
      if (emergencyNoteInput) emergencyNoteInput.value = "";
      loadEmergencyStatus();
    }
  });
}
if (deactivateEmergencyBtn) {
  deactivateEmergencyBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/facility/emergency/deactivate", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        triggered_by: (currentAuthUser && currentAuthUser.username) ? currentAuthUser.username : "admin",
        note: (emergencyNoteInput ? emergencyNoteInput.value : "").trim(),
      }),
    });
    if (resp.ok) {
      showToast("Acil Durum", "Normal işletim moduna dönüldü", "ok");
      loadEmergencyStatus();
    }
  });
}

const inspPlateInput = document.getElementById("inspPlateInput");
const inspSeveritySelect = document.getElementById("inspSeveritySelect");
const inspNotesInput = document.getElementById("inspNotesInput");
const createInspectionBtn = document.getElementById("createInspectionBtn");
const inspectionsList = document.getElementById("inspectionsList");
const lostTitleInput = document.getElementById("lostTitleInput");
const lostLocationInput = document.getElementById("lostLocationInput");
const lostPlateInput = document.getElementById("lostPlateInput");
const lostNotesInput = document.getElementById("lostNotesInput");
const reportLostItemBtn = document.getElementById("reportLostItemBtn");
const lostItemsList = document.getElementById("lostItemsList");

async function loadInspectionsSummary() {
  try {
    const resp = await fetch("/v1/facility/inspections/summary?limit=40", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    if (inspectionsList) {
      const list = d.inspections || [];
      inspectionsList.innerHTML = list.length === 0
        ? '<div class="meta">Henüz hasar tutanağı yok.</div>'
        : list.map((x) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(x.plate_text)}</strong> · ${escapeHtml((x.damaged_zones || []).join(", ") || "hasarsız")}</span>`
          + `<span class="badge">${escapeHtml(x.severity)}</span>`
          + `</div>`
        )).join("");
    }
    if (lostItemsList) {
      const items = d.lost_items || [];
      lostItemsList.innerHTML = items.length === 0
        ? '<div class="meta">Henüz kayıp eşya yok.</div>'
        : items.map((it) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(it.title)}</strong> · ${escapeHtml(it.location_found)} ${escapeHtml(it.plate_text || "")}</span>`
          + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
          + `<span class="badge">${escapeHtml(it.status)}</span>`
          + (it.status === "found"
            ? `<button type="button" class="secondary" data-claim-item="${escapeHtml(it.item_id)}">Teslim Edildi</button>`
            : "")
          + `</span></div>`
        )).join("");
    }
  } catch (_err) {}
}

if (createInspectionBtn) {
  createInspectionBtn.addEventListener("click", async () => {
    const zones = Array.from(document.querySelectorAll('input[name="inspZone"]:checked')).map((el) => el.value);
    const resp = await fetch("/v1/facility/inspections/vehicle", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: (inspPlateInput ? inspPlateInput.value : "").trim(),
        inspector: (currentAuthUser && currentAuthUser.username) ? currentAuthUser.username : "operator",
        damaged_zones: zones,
        severity: inspSeveritySelect ? inspSeveritySelect.value : "minor_scratch",
        notes: (inspNotesInput ? inspNotesInput.value : "").trim(),
      }),
    });
    if (resp.ok) {
      showToast("Hasar Tutanağı", "Kayıt oluşturuldu", "ok");
      if (inspPlateInput) inspPlateInput.value = "";
      if (inspNotesInput) inspNotesInput.value = "";
      loadInspectionsSummary();
    } else {
      showToast("Hasar Tutanağı", "Kayıt oluşturulamadı", "err");
    }
  });
}
if (reportLostItemBtn) {
  reportLostItemBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/facility/lost-found", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        title: (lostTitleInput ? lostTitleInput.value : "").trim(),
        category: "personal",
        location_found: (lostLocationInput ? lostLocationInput.value : "").trim(),
        plate_text: (lostPlateInput ? lostPlateInput.value : "").trim(),
        notes: (lostNotesInput ? lostNotesInput.value : "").trim(),
      }),
    });
    if (resp.ok) {
      showToast("Kayıp Eşya", "Eşya kaydedildi", "ok");
      if (lostTitleInput) lostTitleInput.value = "";
      if (lostLocationInput) lostLocationInput.value = "";
      if (lostPlateInput) lostPlateInput.value = "";
      if (lostNotesInput) lostNotesInput.value = "";
      loadInspectionsSummary();
    } else {
      showToast("Kayıp Eşya", "Eşya kaydedilemedi", "err");
    }
  });
}
if (lostItemsList) {
  lostItemsList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-claim-item]");
    if (!btn) return;
    const itemId = btn.getAttribute("data-claim-item");
    if (!itemId) return;
    const resp = await fetch(`/v1/facility/lost-found/${encodeURIComponent(itemId)}/status`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ status: "claimed", claimed_by: "owner" }),
    });
    if (resp.ok) {
      showToast("Kayıp Eşya", "Teslim edildi olarak işaretlendi", "ok");
      loadInspectionsSummary();
    }
  });
}

const retRefreshBtn = document.getElementById("retRefreshBtn");
const retSummaryStrip = document.getElementById("retSummaryStrip");
const retPlateInput = document.getElementById("retPlateInput");
const retTicketInput = document.getElementById("retTicketInput");
const retGateInput = document.getElementById("retGateInput");
const retEtaInput = document.getElementById("retEtaInput");
const createRetrievalBtn = document.getElementById("createRetrievalBtn");
const retrievalList = document.getElementById("retrievalList");

function nextRetrievalStage(status) {
  if (status === "requested") return { next: "assigned", label: "Vale Ata" };
  if (status === "assigned") return { next: "preparing", label: "Hazırlanıyor" };
  if (status === "preparing") return { next: "at_gate", label: "Kapıda" };
  if (status === "at_gate") return { next: "handed_over", label: "Teslim Et" };
  return null;
}

async function loadRetrievalBoard() {
  if (!retSummaryStrip || !retrievalList) return;
  try {
    const resp = await fetch("/v1/commerce/retrieval?limit=50", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    retSummaryStrip.textContent =
      `Talep: ${d.requested_count} | Yolda/Hazırlık: ${d.active_count} `
      + `| Kapıda: ${d.at_gate_count} | Teslim: ${d.handed_over_count}`;
    const list = d.requests || [];
    retrievalList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz araç çağırma talebi yok.</div>'
      : list.map((r) => {
        const nxt = nextRetrievalStage(r.status);
        return `<div class="audit-item">`
          + `<span><strong>${escapeHtml(r.plate_text)}</strong> · ${escapeHtml(r.pickup_gate)} (${r.eta_minutes} dk)</span>`
          + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
          + `<span class="badge">${escapeHtml(r.status)}</span>`
          + (nxt ? `<button type="button" class="secondary" data-ret-id="${escapeHtml(r.request_id)}" data-ret-next="${nxt.next}">${nxt.label}</button>` : "")
          + `</span></div>`;
      }).join("");
  } catch (_err) {}
}

if (retRefreshBtn) retRefreshBtn.addEventListener("click", () => loadRetrievalBoard());
if (createRetrievalBtn) {
  createRetrievalBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/commerce/retrieval", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: (retPlateInput ? retPlateInput.value : "").trim(),
        ticket_code: (retTicketInput ? retTicketInput.value : "").trim(),
        pickup_gate: (retGateInput ? retGateInput.value : "Ana Kapı").trim() || "Ana Kapı",
        eta_minutes: Number(retEtaInput ? retEtaInput.value : 5) || 5,
      }),
    });
    if (resp.ok) {
      showToast("Vale Çağrı", "Araç çağırma talebi açıldı", "ok");
      if (retPlateInput) retPlateInput.value = "";
      if (retTicketInput) retTicketInput.value = "";
      loadRetrievalBoard();
    } else {
      showToast("Vale Çağrı", "Talep açılamadı", "err");
    }
  });
}
if (retrievalList) {
  retrievalList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-ret-id]");
    if (!btn) return;
    const rid = btn.getAttribute("data-ret-id");
    const nxt = btn.getAttribute("data-ret-next");
    if (!rid || !nxt) return;
    const resp = await fetch(`/v1/commerce/retrieval/${encodeURIComponent(rid)}/status`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ status: nxt, valet_runner: "valet1" }),
    });
    if (resp.ok) {
      showToast("Vale Çağrı", `Durum güncellendi: ${nxt}`, "ok");
      loadRetrievalBoard();
    }
  });
}

const corpRefreshBtn = document.getElementById("corpRefreshBtn");
const corpSummaryStrip = document.getElementById("corpSummaryStrip");
const corpNameInput = document.getElementById("corpNameInput");
const corpQuotaInput = document.getElementById("corpQuotaInput");
const corpRateInput = document.getElementById("corpRateInput");
const createCorpBtn = document.getElementById("createCorpBtn");
const corpAccountsList = document.getElementById("corpAccountsList");
const corpInvoicesList = document.getElementById("corpInvoicesList");

async function loadCorporateBilling() {
  if (!corpSummaryStrip) return;
  try {
    const resp = await fetch("/v1/commerce/corporate?limit=40", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    corpSummaryStrip.textContent =
      `Hesap: ${d.total_accounts} | Bağlı Plaka: ${d.total_linked_plates} `
      + `| Faturalanan: ${d.total_invoiced_amount} TRY | Tahsil Edilen: ${d.total_paid_amount} TRY`;
    if (corpAccountsList) {
      const list = d.accounts || [];
      corpAccountsList.innerHTML = list.length === 0
        ? '<div class="meta">Henüz kurumsal hesap yok.</div>'
        : list.map((a) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(a.company_name)}</strong> (${(a.plates || []).length}/${a.vehicle_quota})</span>`
          + `<span class="badge">${escapeHtml(a.account_id)}</span>`
          + `</div>`
        )).join("");
    }
    if (corpInvoicesList) {
      const invs = d.invoices || [];
      corpInvoicesList.innerHTML = invs.length === 0
        ? '<div class="meta">Henüz fatura yok.</div>'
        : invs.map((i) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(i.company_name)}</strong> · ${escapeHtml(i.billing_period)} (${i.total_amount} TRY)</span>`
          + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
          + `<span class="badge">${escapeHtml(i.status)}</span>`
          + (i.status !== "paid" && isAdminUser()
            ? `<button type="button" class="secondary" data-corp-pay="${escapeHtml(i.invoice_id)}">Ödendi</button>`
            : "")
          + `</span></div>`
        )).join("");
    }
  } catch (_err) {}
}

if (corpRefreshBtn) corpRefreshBtn.addEventListener("click", () => loadCorporateBilling());
if (createCorpBtn) {
  createCorpBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/admin/commerce/corporate/accounts", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        company_name: (corpNameInput ? corpNameInput.value : "").trim(),
        vehicle_quota: Number(corpQuotaInput ? corpQuotaInput.value : 10) || 10,
        monthly_rate_per_vehicle: Number(corpRateInput ? corpRateInput.value : 1500) || 1500,
      }),
    });
    if (resp.ok) {
      showToast("Kurumsal Hesap", "Yeni firma hesabı açıldı", "ok");
      if (corpNameInput) corpNameInput.value = "";
      loadCorporateBilling();
    } else {
      showToast("Kurumsal Hesap", "Hesap oluşturulamadı", "err");
    }
  });
}
if (corpInvoicesList) {
  corpInvoicesList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-corp-pay]");
    if (!btn) return;
    const invId = btn.getAttribute("data-corp-pay");
    if (!invId) return;
    const resp = await fetch(`/v1/admin/commerce/corporate/invoices/${encodeURIComponent(invId)}/status`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ status: "paid" }),
    });
    if (resp.ok) {
      showToast("Kurumsal Fatura", "Fatura ödendi olarak işaretlendi", "ok");
      loadCorporateBilling();
    }
  });
}

const clrRefreshBtn = document.getElementById("clrRefreshBtn");
const clrSummaryStrip = document.getElementById("clrSummaryStrip");
const clrPlateInput = document.getElementById("clrPlateInput");
const clrClassSelect = document.getElementById("clrClassSelect");
const clrHeightInput = document.getElementById("clrHeightInput");
const clrLpgCheck = document.getElementById("clrLpgCheck");
const clrEvaluateBtn = document.getElementById("clrEvaluateBtn");
const clrChecksList = document.getElementById("clrChecksList");

async function loadClearanceSummary() {
  if (!clrSummaryStrip || !clrChecksList) return;
  try {
    const resp = await fetch("/v1/commerce/clearance/summary?limit=40", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    const p = d.policy || {};
    clrSummaryStrip.textContent =
      `Maks. Tavan: ${p.max_height_cm} cm | LPG Yasak: ${p.block_lpg_indoor ? "Evet" : "Hayır"} `
      + `| İzin: ${d.allowed_count} | Yönlendirme: ${d.redirected_count} | Ret: ${d.denied_count}`;
    const list = d.checks || [];
    clrChecksList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz kontrol kaydı yok.</div>'
      : list.map((c) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(c.plate_text)}</strong> · ${escapeHtml(c.vehicle_class)} (${c.height_cm} cm) → ${escapeHtml(c.target_zone)}</span>`
        + `<span class="badge">${escapeHtml(c.action)}</span>`
        + `</div>`
      )).join("");
  } catch (_err) {}
}

if (clrRefreshBtn) clrRefreshBtn.addEventListener("click", () => loadClearanceSummary());
if (clrEvaluateBtn) {
  clrEvaluateBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/commerce/clearance/evaluate", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: (clrPlateInput ? clrPlateInput.value : "").trim(),
        vehicle_class: clrClassSelect ? clrClassSelect.value : "sedan",
        height_cm: Number(clrHeightInput ? clrHeightInput.value : 165) || 165,
        has_lpg: Boolean(clrLpgCheck && clrLpgCheck.checked),
      }),
    });
    if (resp.ok) {
      const r = await resp.json();
      showToast("Giriş Kontrolü", `${r.action} → ${r.target_zone}`, r.action === "allow_indoor" ? "ok" : "warn");
      loadClearanceSummary();
    } else {
      showToast("Giriş Kontrolü", "Değerlendirme yapılamadı", "err");
    }
  });
}

const surgeRefreshBtn = document.getElementById("surgeRefreshBtn");
const surgeBaseRateInput = document.getElementById("surgeBaseRateInput");
const surgeHoursInput = document.getElementById("surgeHoursInput");
const surgeOccInput = document.getElementById("surgeOccInput");
const surgeEventInput = document.getElementById("surgeEventInput");
const surgeQuoteBtn = document.getElementById("surgeQuoteBtn");
const surgeQuoteStrip = document.getElementById("surgeQuoteStrip");
const surgeRulesList = document.getElementById("surgeRulesList");

async function loadSurgeRules() {
  if (!surgeRulesList) return;
  try {
    const resp = await fetch("/v1/commerce/pricing/surge", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    const list = d.rules || [];
    surgeRulesList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz dinamik fiyat kuralı yok.</div>'
      : list.map((r) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(r.name)}</strong> · %${r.min_occupancy_pct}+ → ${r.multiplier}x ${escapeHtml(r.event_tag || "")}</span>`
        + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
        + `<span class="badge">${r.active ? "Aktif" : "Pasif"}</span>`
        + (isAdminUser()
          ? `<button type="button" class="secondary" data-surge-id="${escapeHtml(r.rule_id)}" data-surge-active="${r.active ? "false" : "true"}">${r.active ? "Pasifleştir" : "Aktifleştir"}</button>`
          : "")
        + `</span></div>`
      )).join("");
  } catch (_err) {}
}

if (surgeRefreshBtn) surgeRefreshBtn.addEventListener("click", () => loadSurgeRules());
if (surgeQuoteBtn) {
  surgeQuoteBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/commerce/pricing/quote", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        base_hourly_rate: Number(surgeBaseRateInput ? surgeBaseRateInput.value : 50) || 50,
        hours: Number(surgeHoursInput ? surgeHoursInput.value : 2) || 2,
        occupancy_pct: Number(surgeOccInput ? surgeOccInput.value : 0) || 0,
        event_tag: (surgeEventInput ? surgeEventInput.value : "").trim(),
      }),
    });
    if (resp.ok && surgeQuoteStrip) {
      const q = await resp.json();
      surgeQuoteStrip.textContent =
        `Kural: ${q.applied_rule_name} (${q.multiplier}x) | Baz: ${q.base_total} TRY → Toplam: ${q.final_total} TRY`;
    }
  });
}
if (surgeRulesList) {
  surgeRulesList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-surge-id]");
    if (!btn) return;
    const rid = btn.getAttribute("data-surge-id");
    const active = btn.getAttribute("data-surge-active") === "true";
    if (!rid) return;
    const resp = await fetch(`/v1/admin/commerce/pricing/rules/${encodeURIComponent(rid)}/toggle`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ active }),
    });
    if (resp.ok) {
      showToast("Dinamik Fiyat", "Kural durumu güncellendi", "ok");
      loadSurgeRules();
    }
  });
}

const posRefreshBtn = document.getElementById("posRefreshBtn");
const posSummaryStrip = document.getElementById("posSummaryStrip");
const posPlateInput = document.getElementById("posPlateInput");
const posAmountInput = document.getElementById("posAmountInput");
const posMethodSelect = document.getElementById("posMethodSelect");
const posRecordBtn = document.getElementById("posRecordBtn");
const posCountedCashInput = document.getElementById("posCountedCashInput");
const posReconNoteInput = document.getElementById("posReconNoteInput");
const posReconcileBtn = document.getElementById("posReconcileBtn");
const posPaymentsList = document.getElementById("posPaymentsList");
const posReconsList = document.getElementById("posReconsList");

async function loadPosLedger() {
  if (!posSummaryStrip) return;
  try {
    const resp = await fetch("/v1/commerce/pos/summary?limit=40", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    posSummaryStrip.textContent =
      `Toplam: ${d.total_collected} TRY | Nakit: ${d.cash_total} | Kart: ${d.card_total} `
      + `| HGS: ${d.hgs_total} | Kurumsal: ${d.corporate_total}`;
    if (posPaymentsList) {
      const list = d.payments || [];
      posPaymentsList.innerHTML = list.length === 0
        ? '<div class="meta">Henüz tahsilat yok.</div>'
        : list.map((p) => (
          `<div class="audit-item">`
          + `<span><strong>${escapeHtml(p.plate_text)}</strong> · ${p.amount} TRY</span>`
          + `<span class="badge">${escapeHtml(p.method)}</span>`
          + `</div>`
        )).join("");
    }
    if (posReconsList) {
      const rlist = d.reconciliations || [];
      posReconsList.innerHTML = rlist.length === 0
        ? '<div class="meta">Henüz mutabakat yok.</div>'
        : rlist.map((r) => (
          `<div class="audit-item">`
          + `<span><strong>Beklenen: ${r.expected_cash} / Sayılan: ${r.counted_cash} TRY</strong></span>`
          + `<span class="badge">Fark: ${r.variance}</span>`
          + `</div>`
        )).join("");
    }
  } catch (_err) {}
}

if (posRefreshBtn) posRefreshBtn.addEventListener("click", () => loadPosLedger());
if (posRecordBtn) {
  posRecordBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/commerce/pos/payments", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: (posPlateInput ? posPlateInput.value : "").trim(),
        amount: Number(posAmountInput ? posAmountInput.value : 0) || 0,
        method: posMethodSelect ? posMethodSelect.value : "cash",
        operator_name: (currentAuthUser && currentAuthUser.username) ? currentAuthUser.username : "operator",
      }),
    });
    if (resp.ok) {
      showToast("Kasa", "Tahsilat kaydedildi", "ok");
      if (posPlateInput) posPlateInput.value = "";
      loadPosLedger();
    } else {
      showToast("Kasa", "Tahsilat kaydedilemedi", "err");
    }
  });
}
if (posReconcileBtn) {
  posReconcileBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/commerce/pos/reconcile", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        operator_name: (currentAuthUser && currentAuthUser.username) ? currentAuthUser.username : "operator",
        counted_cash: Number(posCountedCashInput ? posCountedCashInput.value : 0) || 0,
        note: (posReconNoteInput ? posReconNoteInput.value : "").trim(),
      }),
    });
    if (resp.ok) {
      const r = await resp.json();
      showToast("Kasa Mutabakatı", `Fark: ${r.variance} TRY`, r.variance === 0 ? "ok" : "warn");
      if (posReconNoteInput) posReconNoteInput.value = "";
      loadPosLedger();
    }
  });
}

const assetRefreshBtn = document.getElementById("assetRefreshBtn");
const assetSummaryStrip = document.getElementById("assetSummaryStrip");
const assetCodeInput = document.getElementById("assetCodeInput");
const assetTypeSelect = document.getElementById("assetTypeSelect");
const assetPrioritySelect = document.getElementById("assetPrioritySelect");
const assetTitleInput = document.getElementById("assetTitleInput");
const createAssetTicketBtn = document.getElementById("createAssetTicketBtn");
const assetTicketsList = document.getElementById("assetTicketsList");

function nextAssetStage(status) {
  if (status === "open") return { next: "assigned", label: "Teknisyen Ata" };
  if (status === "assigned") return { next: "waiting_parts", label: "Parça Bekliyor" };
  if (status === "waiting_parts") return { next: "resolved", label: "Çözüldü" };
  return null;
}

async function loadAssetTickets() {
  if (!assetSummaryStrip || !assetTicketsList) return;
  try {
    const resp = await fetch("/v1/commerce/assets/tickets?limit=50", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    assetSummaryStrip.textContent =
      `Açık: ${d.open_count} | Atandı: ${d.assigned_count} | Parça Bekleyen: ${d.waiting_parts_count} `
      + `| Çözülen: ${d.resolved_count} | Ort. MTTR: ${d.avg_mttr_minutes} dk`;
    const list = d.tickets || [];
    assetTicketsList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz bakım bileti yok.</div>'
      : list.map((t) => {
        const nxt = nextAssetStage(t.status);
        return `<div class="audit-item">`
          + `<span><strong>${escapeHtml(t.asset_code)}</strong> · ${escapeHtml(t.title)} (${escapeHtml(t.priority)})</span>`
          + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
          + `<span class="badge">${escapeHtml(t.status)}</span>`
          + (nxt ? `<button type="button" class="secondary" data-asset-id="${escapeHtml(t.ticket_id)}" data-asset-next="${nxt.next}">${nxt.label}</button>` : "")
          + `</span></div>`;
      }).join("");
  } catch (_err) {}
}

if (assetRefreshBtn) assetRefreshBtn.addEventListener("click", () => loadAssetTickets());
if (createAssetTicketBtn) {
  createAssetTicketBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/commerce/assets/tickets", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        asset_code: (assetCodeInput ? assetCodeInput.value : "").trim(),
        asset_type: assetTypeSelect ? assetTypeSelect.value : "barrier",
        priority: assetPrioritySelect ? assetPrioritySelect.value : "medium",
        title: (assetTitleInput ? assetTitleInput.value : "").trim(),
      }),
    });
    if (resp.ok) {
      showToast("Donanım Bakım", "Arıza bileti açıldı", "ok");
      if (assetCodeInput) assetCodeInput.value = "";
      if (assetTitleInput) assetTitleInput.value = "";
      loadAssetTickets();
    } else {
      showToast("Donanım Bakım", "Bilet oluşturulamadı", "err");
    }
  });
}
if (assetTicketsList) {
  assetTicketsList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-asset-id]");
    if (!btn) return;
    const tid = btn.getAttribute("data-asset-id");
    const nxt = btn.getAttribute("data-asset-next");
    if (!tid || !nxt) return;
    const resp = await fetch(`/v1/commerce/assets/tickets/${encodeURIComponent(tid)}/status`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ status: nxt, technician: "tech1" }),
    });
    if (resp.ok) {
      showToast("Donanım Bakım", `Durum: ${nxt}`, "ok");
      loadAssetTickets();
    }
  });
}

const dlvRefreshBtn = document.getElementById("dlvRefreshBtn");
const dlvSummaryStrip = document.getElementById("dlvSummaryStrip");
const dlvPlateInput = document.getElementById("dlvPlateInput");
const dlvCompanyInput = document.getElementById("dlvCompanyInput");
const dlvTypeSelect = document.getElementById("dlvTypeSelect");
const dlvBlockInput = document.getElementById("dlvBlockInput");
const dlvMinutesSelect = document.getElementById("dlvMinutesSelect");
const issueDeliveryBtn = document.getElementById("issueDeliveryBtn");
const deliveriesList = document.getElementById("deliveriesList");

async function loadDeliveries() {
  if (!dlvSummaryStrip || !deliveriesList) return;
  try {
    const resp = await fetch("/v1/campus/deliveries?limit=50", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    dlvSummaryStrip.textContent =
      `Aktif: ${d.active_count} | Süre Aşımı: ${d.overstay_count} | Çıkış Yapan: ${d.completed_count}`;
    const list = d.passes || [];
    deliveriesList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz teslimat izni yok.</div>'
      : list.map((p) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(p.plate_text)}</strong> · ${escapeHtml(p.company_name)} (${escapeHtml(p.target_block)}, ${p.allowed_minutes} dk)</span>`
        + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
        + `<span class="badge">${escapeHtml(p.status === "overstay" ? `AŞIM +${p.overstay_minutes}dk` : p.status)}</span>`
        + (p.status !== "completed"
          ? `<button type="button" class="secondary" data-dlv-complete="${escapeHtml(p.pass_id)}">Çıkış Yap</button>`
          : "")
        + `</span></div>`
      )).join("");
  } catch (_err) {}
}

if (dlvRefreshBtn) dlvRefreshBtn.addEventListener("click", () => loadDeliveries());
if (issueDeliveryBtn) {
  issueDeliveryBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/campus/deliveries", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: (dlvPlateInput ? dlvPlateInput.value : "").trim(),
        company_name: (dlvCompanyInput ? dlvCompanyInput.value : "").trim(),
        delivery_type: dlvTypeSelect ? dlvTypeSelect.value : "courier",
        target_block: (dlvBlockInput ? dlvBlockInput.value : "A Blok").trim() || "A Blok",
        allowed_minutes: Number(dlvMinutesSelect ? dlvMinutesSelect.value : 30) || 30,
      }),
    });
    if (resp.ok) {
      showToast("Kargo Kapısı", "Süreli geçiş izni verildi", "ok");
      if (dlvPlateInput) dlvPlateInput.value = "";
      if (dlvCompanyInput) dlvCompanyInput.value = "";
      loadDeliveries();
    } else {
      showToast("Kargo Kapısı", "İzin oluşturulamadı", "err");
    }
  });
}
if (deliveriesList) {
  deliveriesList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-dlv-complete]");
    if (!btn) return;
    const pid = btn.getAttribute("data-dlv-complete");
    if (!pid) return;
    const resp = await fetch(`/v1/campus/deliveries/${encodeURIComponent(pid)}/complete`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
    });
    if (resp.ok) {
      showToast("Kargo Kapısı", "Teslimat çıkışı kaydedildi", "ok");
      loadDeliveries();
    }
  });
}

const bayRefreshBtn = document.getElementById("bayRefreshBtn");
const baySummaryStrip = document.getElementById("baySummaryStrip");
const baySlotInput = document.getElementById("baySlotInput");
const bayPlateInput = document.getElementById("bayPlateInput");
const bayRoleSelect = document.getElementById("bayRoleSelect");
const bayStartInput = document.getElementById("bayStartInput");
const bayEndInput = document.getElementById("bayEndInput");
const createBayAllocBtn = document.getElementById("createBayAllocBtn");
const bayAllocationsList = document.getElementById("bayAllocationsList");

async function loadBaySharing() {
  if (!baySummaryStrip || !bayAllocationsList) return;
  try {
    const resp = await fetch("/v1/campus/bay-sharing?limit=60", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    baySummaryStrip.textContent = `Plan: ${d.total_allocations} | Paylaşılan Cep: ${d.unique_slots}`;
    const list = d.allocations || [];
    bayAllocationsList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz paylaşım planı yok.</div>'
      : list.map((a) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(a.slot_id)}</strong> · ${escapeHtml(a.plate_text)} (${a.start_hour}:00–${a.end_hour}:00 · ${escapeHtml(a.role)})</span>`
        + `<button type="button" class="secondary" data-bay-del="${escapeHtml(a.allocation_id)}">Sil</button>`
        + `</div>`
      )).join("");
  } catch (_err) {}
}

if (bayRefreshBtn) bayRefreshBtn.addEventListener("click", () => loadBaySharing());
if (createBayAllocBtn) {
  createBayAllocBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/campus/bay-sharing", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        slot_id: (baySlotInput ? baySlotInput.value : "").trim(),
        plate_text: (bayPlateInput ? bayPlateInput.value : "").trim(),
        role: bayRoleSelect ? bayRoleSelect.value : "office_day",
        start_hour: Number(bayStartInput ? bayStartInput.value : 8),
        end_hour: Number(bayEndInput ? bayEndInput.value : 18),
      }),
    });
    if (resp.ok) {
      showToast("Park Paylaşımı", "Plan eklendi", "ok");
      loadBaySharing();
    } else {
      showToast("Park Paylaşımı", "Saat çakışması veya geçersiz aralık", "err");
    }
  });
}
if (bayAllocationsList) {
  bayAllocationsList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-bay-del]");
    if (!btn) return;
    const aid = btn.getAttribute("data-bay-del");
    if (!aid) return;
    const resp = await fetch(`/v1/campus/bay-sharing/${encodeURIComponent(aid)}`, {
      method: "DELETE",
      headers: getApiHeaders(),
    });
    if (resp.ok) {
      showToast("Park Paylaşımı", "Plan silindi", "ok");
      loadBaySharing();
    }
  });
}

const dspRefreshBtn = document.getElementById("dspRefreshBtn");
const dspSummaryStrip = document.getElementById("dspSummaryStrip");
const dspPlateInput = document.getElementById("dspPlateInput");
const dspReasonSelect = document.getElementById("dspReasonSelect");
const dspChargedInput = document.getElementById("dspChargedInput");
const dspRefundInput = document.getElementById("dspRefundInput");
const createDisputeBtn = document.getElementById("createDisputeBtn");
const disputesList = document.getElementById("disputesList");

async function loadDisputes() {
  if (!dspSummaryStrip || !disputesList) return;
  try {
    const resp = await fetch("/v1/campus/disputes?limit=50", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    dspSummaryStrip.textContent =
      `Açık: ${d.open_count} | İade Onaylı: ${d.approved_count} `
      + `| Red: ${d.rejected_count} | Toplam İade: ${d.total_refunded} TRY`;
    const list = d.disputes || [];
    disputesList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz itiraz kaydı yok.</div>'
      : list.map((x) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(x.plate_text)}</strong> · ${escapeHtml(x.reason)} (${x.requested_refund}/${x.charged_amount} TRY)</span>`
        + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
        + `<span class="badge">${escapeHtml(x.status)}</span>`
        + (x.status === "open" && isAdminUser()
          ? `<button type="button" class="secondary" data-dsp-id="${escapeHtml(x.dispute_id)}" data-dsp-act="approved_refund" data-dsp-amt="${x.requested_refund}">Onayla</button>`
            + `<button type="button" class="secondary" data-dsp-id="${escapeHtml(x.dispute_id)}" data-dsp-act="rejected" data-dsp-amt="0">Reddet</button>`
          : "")
        + `</span></div>`
      )).join("");
  } catch (_err) {}
}

if (dspRefreshBtn) dspRefreshBtn.addEventListener("click", () => loadDisputes());
if (createDisputeBtn) {
  createDisputeBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/campus/disputes", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: (dspPlateInput ? dspPlateInput.value : "").trim(),
        reason: dspReasonSelect ? dspReasonSelect.value : "plate_misread",
        charged_amount: Number(dspChargedInput ? dspChargedInput.value : 0) || 0,
        requested_refund: Number(dspRefundInput ? dspRefundInput.value : 0) || 0,
      }),
    });
    if (resp.ok) {
      showToast("İtiraz Masası", "İtiraz kaydı açıldı", "ok");
      if (dspPlateInput) dspPlateInput.value = "";
      loadDisputes();
    } else {
      showToast("İtiraz Masası", "Geçersiz tutar veya plaka", "err");
    }
  });
}
if (disputesList) {
  disputesList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-dsp-id]");
    if (!btn) return;
    const did = btn.getAttribute("data-dsp-id");
    const act = btn.getAttribute("data-dsp-act");
    const amt = Number(btn.getAttribute("data-dsp-amt") || 0);
    if (!did || !act) return;
    const resp = await fetch(`/v1/admin/campus/disputes/${encodeURIComponent(did)}/resolve`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        status: act,
        approved_refund: amt,
        reviewer: (currentAuthUser && currentAuthUser.username) ? currentAuthUser.username : "admin",
      }),
    });
    if (resp.ok) {
      showToast("İtiraz Masası", act === "approved_refund" ? "İade onaylandı" : "İtiraz reddedildi", "ok");
      loadDisputes();
    }
  });
}

const envRefreshBtn = document.getElementById("envRefreshBtn");
const envSummaryStrip = document.getElementById("envSummaryStrip");
const envFloorsGrid = document.getElementById("envFloorsGrid");
const envFloorSelect = document.getElementById("envFloorSelect");
const envCoInput = document.getElementById("envCoInput");
const envTempInput = document.getElementById("envTempInput");
const envHumInput = document.getElementById("envHumInput");
const envRecordBtn = document.getElementById("envRecordBtn");

async function loadEnvironment() {
  if (!envSummaryStrip || !envFloorsGrid) return;
  try {
    const resp = await fetch("/v1/campus/environment?limit=20", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    envSummaryStrip.textContent =
      `Kat Sayısı: ${(d.floors || []).length} | Uyarılı Kat: ${d.warning_floors_count}`;
    envFloorsGrid.innerHTML = (d.floors || []).map((f) => {
      const cls = f.last_level === "good" ? "slot-available" : (f.last_level === "moderate" ? "slot-reserved" : "slot-occupied");
      return `<div class="slot-tile ${cls}">`
        + `<span class="slot-id">${escapeHtml(f.floor)}</span>`
        + `<span class="slot-meta">CO: ${f.last_co_ppm} ppm · ${escapeHtml(f.last_level)}</span>`
        + `<span class="slot-plate">Fan: ${escapeHtml(f.fan_mode)}</span>`
        + `</div>`;
    }).join("");
  } catch (_err) {}
}

if (envRefreshBtn) envRefreshBtn.addEventListener("click", () => loadEnvironment());
if (envRecordBtn) {
  envRecordBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/campus/environment/readings", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        floor: envFloorSelect ? envFloorSelect.value : "K1",
        co_ppm: Number(envCoInput ? envCoInput.value : 0) || 0,
        temperature_c: Number(envTempInput ? envTempInput.value : 22) || 22,
        humidity_pct: Number(envHumInput ? envHumInput.value : 45) || 45,
      }),
    });
    if (resp.ok) {
      const r = await resp.json();
      showToast("Hava Kalitesi", `${r.floor}: ${r.quality_level} (Fan: ${r.fan_mode_applied})`, r.quality_level === "good" ? "ok" : "warn");
      loadEnvironment();
    }
  });
}

const abdRefreshBtn = document.getElementById("abdRefreshBtn");
const abdSummaryStrip = document.getElementById("abdSummaryStrip");
const abdPlateInput = document.getElementById("abdPlateInput");
const abdSlotInput = document.getElementById("abdSlotInput");
const abdDaysInput = document.getElementById("abdDaysInput");
const abdNotesInput = document.getElementById("abdNotesInput");
const createAbandonedBtn = document.getElementById("createAbandonedBtn");
const abandonedList = document.getElementById("abandonedList");

function nextAbandonedStage(stage) {
  if (stage === "flagged") return { next: "notice_placed", label: "Uyarı Bırakıldı" };
  if (stage === "notice_placed") return { next: "police_notified", label: "Emniyete Bildir" };
  if (stage === "police_notified") return { next: "towed", label: "Çekildi" };
  return null;
}

async function loadAbandonedCases() {
  if (!abdSummaryStrip || !abandonedList) return;
  try {
    const resp = await fetch("/v1/campus/abandoned?limit=50", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    abdSummaryStrip.textContent =
      `Tespit: ${d.flagged_count} | Uyarı: ${d.notice_count} | Emniyet: ${d.police_count} | Çekilen: ${d.towed_count}`;
    const list = d.cases || [];
    abandonedList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz vaka yok.</div>'
      : list.map((c) => {
        const nxt = nextAbandonedStage(c.stage);
        return `<div class="audit-item">`
          + `<span><strong>${escapeHtml(c.plate_text)}</strong> · ${escapeHtml(c.location_slot)} (${c.days_parked} gün)</span>`
          + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
          + `<span class="badge">${escapeHtml(c.stage)}</span>`
          + (nxt ? `<button type="button" class="secondary" data-abd-id="${escapeHtml(c.case_id)}" data-abd-next="${nxt.next}">${nxt.label}</button>` : "")
          + `</span></div>`;
      }).join("");
  } catch (_err) {}
}

if (abdRefreshBtn) abdRefreshBtn.addEventListener("click", () => loadAbandonedCases());
if (createAbandonedBtn) {
  createAbandonedBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/campus/abandoned", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: (abdPlateInput ? abdPlateInput.value : "").trim(),
        location_slot: (abdSlotInput ? abdSlotInput.value : "").trim(),
        days_parked: Number(abdDaysInput ? abdDaysInput.value : 1) || 1,
        notes: (abdNotesInput ? abdNotesInput.value : "").trim(),
      }),
    });
    if (resp.ok) {
      showToast("Terk Edilmiş Araç", "Vaka oluşturuldu", "ok");
      if (abdPlateInput) abdPlateInput.value = "";
      if (abdSlotInput) abdSlotInput.value = "";
      loadAbandonedCases();
    }
  });
}
if (abandonedList) {
  abandonedList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-abd-id]");
    if (!btn) return;
    const cid = btn.getAttribute("data-abd-id");
    const nxt = btn.getAttribute("data-abd-next");
    if (!cid || !nxt) return;
    const resp = await fetch(`/v1/campus/abandoned/${encodeURIComponent(cid)}/stage`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ stage: nxt }),
    });
    if (resp.ok) {
      showToast("Terk Edilmiş Araç", `Aşama: ${nxt}`, "ok");
      loadAbandonedCases();
    }
  });
}

const accRefreshBtn = document.getElementById("accRefreshBtn");
const accSummaryStrip = document.getElementById("accSummaryStrip");
const accPlateInput = document.getElementById("accPlateInput");
const accNeedSelect = document.getElementById("accNeedSelect");
const accLocInput = document.getElementById("accLocInput");
const createAccBtn = document.getElementById("createAccBtn");
const accessibilityList = document.getElementById("accessibilityList");

async function loadAccessibility() {
  if (!accSummaryStrip || !accessibilityList) return;
  try {
    const resp = await fetch("/v1/campus/accessibility?limit=50", { headers: getApiHeaders() });
    if (!resp.ok) return;
    const d = await resp.json();
    accSummaryStrip.textContent =
      `Talep: ${d.requested_count} | Yolda: ${d.dispatched_count} `
      + `| Tamamlanan: ${d.completed_count} | Ort. Yanıt: ${d.avg_response_minutes} dk`;
    const list = d.requests || [];
    accessibilityList.innerHTML = list.length === 0
      ? '<div class="meta">Henüz destek talebi yok.</div>'
      : list.map((r) => (
        `<div class="audit-item">`
        + `<span><strong>${escapeHtml(r.plate_text)}</strong> · ${escapeHtml(r.need_type)} (${escapeHtml(r.location)})</span>`
        + `<span style="display: inline-flex; gap: 6px; align-items: center;">`
        + `<span class="badge">${escapeHtml(r.status)}</span>`
        + (r.status === "requested"
          ? `<button type="button" class="secondary" data-acc-id="${escapeHtml(r.request_id)}" data-acc-next="dispatched">Yönlendir</button>`
          : (r.status === "dispatched"
            ? `<button type="button" class="secondary" data-acc-id="${escapeHtml(r.request_id)}" data-acc-next="completed">Tamamlandı</button>`
            : ""))
        + `</span></div>`
      )).join("");
  } catch (_err) {}
}

if (accRefreshBtn) accRefreshBtn.addEventListener("click", () => loadAccessibility());
if (createAccBtn) {
  createAccBtn.addEventListener("click", async () => {
    const resp = await fetch("/v1/campus/accessibility", {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        plate_text: (accPlateInput ? accPlateInput.value : "").trim(),
        need_type: accNeedSelect ? accNeedSelect.value : "wheelchair",
        location: (accLocInput ? accLocInput.value : "").trim(),
      }),
    });
    if (resp.ok) {
      showToast("Destek Masası", "Öncelikli destek talebi açıldı", "ok");
      if (accPlateInput) accPlateInput.value = "";
      if (accLocInput) accLocInput.value = "";
      loadAccessibility();
    }
  });
}
const mobileBottomNav = document.getElementById("mobileBottomNav");
const mobileBottomMenuBtn = document.getElementById("mobileBottomMenuBtn");
if (mobileBottomNav) {
  mobileBottomNav.querySelectorAll("button[data-mobile-nav]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const targetNav = btn.getAttribute("data-mobile-nav");
      const targetLink = targetNav ? document.querySelector(`.sidebar-link[data-nav="${targetNav}"]`) : null;
      if (targetLink) targetLink.click();
      mobileBottomNav.querySelectorAll("button[data-mobile-nav]").forEach((b) => {
        b.classList.toggle("active", b === btn);
      });
    });
  });
}
if (mobileBottomMenuBtn) {
  mobileBottomMenuBtn.addEventListener("click", () => {
    if (erpSidebar) erpSidebar.classList.toggle("open");
    if (sidebarBackdrop) sidebarBackdrop.classList.toggle("hidden");
  });
}

if (accessibilityList) {
  accessibilityList.addEventListener("click", async (ev) => {
    const btn = ev.target.closest("button[data-acc-id]");
    if (!btn) return;
    const rid = btn.getAttribute("data-acc-id");
    const nxt = btn.getAttribute("data-acc-next");
    if (!rid || !nxt) return;
    const resp = await fetch(`/v1/campus/accessibility/${encodeURIComponent(rid)}/status`, {
      method: "POST",
      headers: getApiHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({ status: nxt, attendant: "support1", assigned_bay: "A11" }),
    });
    if (resp.ok) {
      showToast("Destek Masası", `Durum: ${nxt}`, "ok");
      loadAccessibility();
    }
  });
}
