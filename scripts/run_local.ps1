param(
    [ValidateSet("menu", "all", "api", "demo", "check")]
    [string]$Mode = "menu",
    [int]$Port = 8000,
    [switch]$NoBrowser,
    [switch]$NoReload
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $RepoRoot

function Get-VenvExe {
    param([string]$Name)
    return (Join-Path $RepoRoot ".venv\Scripts\$Name")
}

function Invoke-Tool {
    param(
        [string]$Label,
        [string]$Exe,
        [string[]]$Arguments
    )
    Write-Host ""
    Write-Host "[STEP] $Label" -ForegroundColor Cyan
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Komut basarisiz oldu ($LASTEXITCODE): $Exe $($Arguments -join ' ')"
    }
}

function Invoke-CliEntrypoint {
    param(
        [string]$Label,
        [string]$ExeName,
        [string]$ModuleEntry,
        [string[]]$Arguments
    )
    $exePath = Get-VenvExe $ExeName
    if (Test-Path $exePath) {
        Invoke-Tool $Label $exePath $Arguments
        return
    }
    $pyArgs = @("-c", "import sys; from $ModuleEntry import main; sys.exit(main() or 0)") + $Arguments
    Invoke-Tool $Label (Get-VenvExe "python.exe") $pyArgs
}

function Ensure-Venv {
    $pythonExe = Get-VenvExe "python.exe"
    if (-not (Test-Path $pythonExe)) {
        Invoke-Tool "Sanal ortam kuruluyor (uv sync --locked --dev)" "uv" @("sync", "--locked", "--dev")
    }
}

function Ensure-LocalModels {
    param([switch]$ForceRebuild)
    $detOnnx = Join-Path $RepoRoot "artifacts\models\detector.onnx"
    $recOnnx = Join-Path $RepoRoot "artifacts\models\recognizer.onnx"
    if ((-not $ForceRebuild) -and (Test-Path $detOnnx) -and (Test-Path $recOnnx)) {
        Write-Host "[INFO] Mevcut ONNX modelleri bulundu: artifacts\models" -ForegroundColor Green
        return
    }

    Invoke-CliEntrypoint "Sentetik veri seti ve kalite denetimi hazirlaniyor" "prepare_dataset.exe" "plate_vision.data.cli" @(
        "--output-dir", "artifacts/local_data",
        "--country-code", "TR",
        "--synthetic-count", "24",
        "--seed", "42",
        "--write-audit-report"
    )
    Invoke-CliEntrypoint "Hizli yerel detector egitimi calistiriliyor" "train_detector.exe" "plate_vision.detection.cli" @(
        "--config", "configs/detection/local_fast.yaml",
        "--dataset-yaml", "artifacts/local_data/yolo/dataset.yaml",
        "--output-dir", "checkpoints/detector"
    )
    Invoke-CliEntrypoint "Hizli yerel recognizer egitimi calistiriliyor" "train_recognizer.exe" "plate_vision.recognition.cli" @(
        "--config", "configs/recognition/local_fast.yaml",
        "--manifest-dir", "artifacts/local_data/recognizer",
        "--output-dir", "checkpoints/recognizer"
    )
    Invoke-CliEntrypoint "Modeller ONNX formatina aktariliyor" "export_models.exe" "plate_vision.export.cli" @(
        "--detector-checkpoint", "checkpoints/detector/best.ckpt.json",
        "--recognizer-checkpoint", "checkpoints/recognizer/best.ckpt.json",
        "--output-dir", "artifacts/models",
        "--quantize-int8"
    )
}

function Invoke-LocalDemo {
    Ensure-LocalModels -ForceRebuild

    Invoke-CliEntrypoint "Uctan uca pipeline degerlendirmesi calistiriliyor" "evaluate_pipeline.exe" "plate_vision.evaluation.cli" @(
        "--detector-onnx", "artifacts/models/detector.onnx",
        "--recognizer-onnx", "artifacts/models/recognizer.onnx",
        "--test-manifest", "artifacts/local_data/recognizer/recognizer_test.jsonl",
        "--output-dir", "artifacts/eval",
        "--country-code", "TR"
    )

    $rawDir = Join-Path $RepoRoot "artifacts\local_data\raw_synthetic"
    $sample = Get-ChildItem -Path $rawDir -Filter "*.png" | Sort-Object Name | Select-Object -First 1
    if ($null -eq $sample) {
        throw "Ornek PNG dosyasi bulunamadi: $rawDir"
    }

    Invoke-CliEntrypoint "Tek gorsel uzerinde plaka tahmini calistiriliyor" "predict_plate.exe" "plate_vision.pipeline.cli" @(
        "--detector-onnx", "artifacts/models/detector.onnx",
        "--recognizer-onnx", "artifacts/models/recognizer.onnx",
        "--image", $sample.FullName,
        "--country-code", "TR",
        "--output-json", "artifacts/predictions.json"
    )

    Invoke-CliEntrypoint "Video kare akisi uzerinde plaka ve trafik analizi calistiriliyor" "predict_video.exe" "plate_vision.video.cli" @(
        "--detector-onnx", "artifacts/models/detector.onnx",
        "--recognizer-onnx", "artifacts/models/recognizer.onnx",
        "--frames-dir", "artifacts/local_data/raw_synthetic",
        "--frame-stride", "1",
        "--max-frames", "10",
        "--fps", "25",
        "--country-code", "TR",
        "--check-tamper",
        "--output-json", "artifacts/video_report.json"
    )

    Write-Host ""
    Write-Host "[OK] Demo tamamlandi. Uretilen dosyalar:" -ForegroundColor Green
    Write-Host "  - artifacts/local_data/dataset_audit_report.json"
    Write-Host "  - artifacts/models/detector.onnx"
    Write-Host "  - artifacts/models/recognizer.onnx"
    Write-Host "  - artifacts/eval/evaluation_report.json"
    Write-Host "  - artifacts/predictions.json"
    Write-Host "  - artifacts/video_report.json"
}

function Find-AvailablePort {
    param([int]$StartPort)
    for ($candidate = $StartPort; $candidate -le ($StartPort + 50); $candidate++) {
        $listener = $null
        try {
            $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $candidate)
            $listener.ExclusiveAddressUse = $true
            $listener.Start()
            return $candidate
        }
        catch {
            continue
        }
        finally {
            if ($null -ne $listener) {
                $listener.Stop()
            }
        }
    }
    throw "Bos port bulunamadi: $StartPort - $($StartPort + 50)"
}

function Test-FastAlprInstalled {
    $pyExe = Get-VenvExe "python.exe"
    if (-not (Test-Path $pyExe)) {
        return $false
    }
    & $pyExe -c "import fast_alpr, cv2" 2>$null
    return ($LASTEXITCODE -eq 0)
}

function Start-ApiServer {
    $srcDir = Join-Path $RepoRoot "src"
    if ([string]::IsNullOrWhiteSpace($env:PYTHONPATH)) {
        $env:PYTHONPATH = $srcDir
    }
    else {
        $env:PYTHONPATH = "$srcDir;$($env:PYTHONPATH)"
    }
    if ([string]::IsNullOrWhiteSpace($env:PLATE_VISION_INFERENCE_BACKEND)) {
        if (Test-FastAlprInstalled) {
            $env:PLATE_VISION_INFERENCE_BACKEND = "fast_alpr"
            Write-Host "[INFO] Gercek ALPR motoru aktif (fast-alpr ONNX: yolo-v9-s-608 + cct-s-v2-global)" -ForegroundColor Green
        }
        else {
            $env:PLATE_VISION_INFERENCE_BACKEND = "onnx"
        }
    }
    if ($env:PLATE_VISION_INFERENCE_BACKEND -ne "fast_alpr") {
        Ensure-LocalModels
    }
    if ([string]::IsNullOrWhiteSpace($env:PLATE_VISION_AUDIT_SQLITE_PATH)) {
        $env:PLATE_VISION_AUDIT_SQLITE_PATH = "artifacts/local_audit.db"
    }
    if ([string]::IsNullOrWhiteSpace($env:PLATE_VISION_WATCHLIST_PATH)) {
        $env:PLATE_VISION_WATCHLIST_PATH = "artifacts/local_watchlist.json"
    }
    if ([string]::IsNullOrWhiteSpace($env:PLATE_VISION_DOMAIN_SQLITE_PATH)) {
        $env:PLATE_VISION_DOMAIN_SQLITE_PATH = "artifacts/local_domain.db"
    }
    if ([string]::IsNullOrWhiteSpace($env:PLATE_VISION_AUTH_SQLITE_PATH)) {
        $env:PLATE_VISION_AUTH_SQLITE_PATH = "artifacts/local_auth.db"
    }
    if ([string]::IsNullOrWhiteSpace($env:PLATE_VISION_RATE_LIMIT_RPM)) {
        $env:PLATE_VISION_RATE_LIMIT_RPM = "3600"
    }
    $activePort = Find-AvailablePort -StartPort $Port
    $baseUrl = "http://127.0.0.1:$activePort"
    if ($activePort -ne $Port) {
        Write-Host ""
        Write-Host "[UYARI] Port $Port su anda baska bir sunucu tarafindan kullaniliyor (muhtemelen eski bir oturum)." -ForegroundColor Yellow
        Write-Host "[UYARI] Yeni sunucu port $activePort uzerinde aciliyor. Tarayicida $baseUrl/ adresini acin veya port $Port uzerindeki eski sureci kapatin." -ForegroundColor Yellow
    }
    Write-Host ""
    Write-Host "[INFO] FastAPI servisi baslatiliyor: $baseUrl" -ForegroundColor Green
    Write-Host "  Web Tarayici : $baseUrl/"
    Write-Host "  Swagger UI   : $baseUrl/docs"
    Write-Host "  Healthz      : $baseUrl/healthz"
    Write-Host "  Readyz       : $baseUrl/readyz"
    Write-Host "  Metrics      : $baseUrl/metrics"
    Write-Host "  Durdurmak icin Ctrl+C kullanin."

    if (-not $NoBrowser) {
        $browserCmd = "Start-Sleep -Seconds 2; Start-Process '$baseUrl/'"
        Start-Process powershell -WindowStyle Hidden -ArgumentList @("-NoProfile", "-Command", $browserCmd) | Out-Null
    }

    $uvicornArgs = @(
        "plate_vision.serving.app:create_app",
        "--factory",
        "--host",
        "127.0.0.1",
        "--port",
        "$activePort"
    )
    if (-not $NoReload) {
        $uvicornArgs += @("--reload", "--reload-dir", $srcDir)
    }
    & (Get-VenvExe "uvicorn.exe") @uvicornArgs
    if ($LASTEXITCODE -ne 0) {
        throw "Uvicorn sunucusu hata kodu ile sonlandi: $LASTEXITCODE"
    }
}

function Invoke-Checks {
    Invoke-Tool "Ruff lint kontrolu" (Get-VenvExe "ruff.exe") @("check", ".")
    Invoke-Tool "Ruff format kontrolu" (Get-VenvExe "ruff.exe") @("format", "--check", ".")
    Invoke-Tool "Mypy tip kontrolu" (Get-VenvExe "mypy.exe") @("src", "tests")
    Invoke-Tool "Birim testleri" (Get-VenvExe "pytest.exe") @("tests/unit", "-q", "--cov-fail-under=0")
}

try {
    Ensure-Venv
    $selectedMode = $Mode
    if ($selectedMode -eq "menu") {
        Write-Host ""
        Write-Host "=== Plate-Vision Yerel Calistirici ===" -ForegroundColor Cyan
        Write-Host "1) Tam kurulum + CLI Demosu + Web Arayuzu (Varsayilan)"
        Write-Host "2) Sadece Web Arayuzu ve FastAPI Sunucusu (modeller yoksa otomatik uretir)"
        Write-Host "3) Sadece uctan uca CLI Demosu (veri -> egitim -> ONNX -> tahmin)"
        Write-Host "4) Kod kalitesi ve birim testleri (ruff, mypy, pytest)"
        $choice = Read-Host "Seciminiz [1-4, varsayilan 1]"
        switch ($choice.Trim()) {
            "" { $selectedMode = "all" }
            "1" { $selectedMode = "all" }
            "2" { $selectedMode = "api" }
            "3" { $selectedMode = "demo" }
            "4" { $selectedMode = "check" }
            default { throw "Gecersiz secim: $choice" }
        }
    }

    switch ($selectedMode) {
        "all" {
            Invoke-LocalDemo
            Start-ApiServer
        }
        "api" { Start-ApiServer }
        "demo" { Invoke-LocalDemo }
        "check" { Invoke-Checks }
    }
}
catch {
    Write-Host "[HATA] $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
