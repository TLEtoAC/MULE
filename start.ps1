# ============================================================
#  DETECTRA — Full Stack Launcher (PowerShell)
#  Each service opens in its own titled terminal window.
# ============================================================

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path

# ── Detect Python ────────────────────────────────────────────
$Python = "python"
if (Test-Path "$Root\venv\Scripts\python.exe") {
    $Python = "$Root\venv\Scripts\python.exe"
}

# ── Service definitions ───────────────────────────────────────
$Services = @(
    @{ Title = "DETECTRA | Main Backend :5001";  Dir = "$Root\backend";                                                                    Cmd = "$Python server.py" },
    @{ Title = "DETECTRA | Bank Backend :5002";  Dir = "$Root\web\src\features\banks\bank_section\backend";                                Cmd = "$Python server.py" },
    @{ Title = "DETECTRA | RBI Backend  :5003";  Dir = "$Root\web\src\features\rbi\rbi_section\backend";                                   Cmd = "$Python server.py" },
    @{ Title = "DETECTRA | Main Web     :5173";  Dir = "$Root\web";                                                                        Cmd = "npm run dev" },
    @{ Title = "DETECTRA | Bank Web     :5175";  Dir = "$Root\web\src\features\banks\bank_section\bank-web";                               Cmd = "npm run dev" },
    @{ Title = "DETECTRA | RBI Web      :5174";  Dir = "$Root\web\src\features\rbi\rbi_section\rbi-web";                                   Cmd = "npm run dev" }
)

Write-Host ""
Write-Host "  ╔══════════════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "  ║        DETECTRA — Full Stack Launcher            ║" -ForegroundColor Cyan
Write-Host "  ╚══════════════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

$i = 1
# ── Copy bank logos into bank-web public folder ──────────────
$LogoSrc = "$Root\web\src\features\banks\bank_section\logo banks"
$LogoDst = "$Root\web\src\features\banks\bank_section\bank-web\public\assets\logos"
if (-not (Test-Path $LogoDst)) { New-Item -ItemType Directory -Path $LogoDst -Force | Out-Null }
@(
    @{ Src = "sbi logo.jpg";                  Dst = "sbi.jpg"  },
    @{ Src = "HDFC-Bank-logo.jpg";            Dst = "hdfc.jpg" },
    @{ Src = "axis bank logo.jpg";            Dst = "axis.jpg" },
    @{ Src = "pnb logo.jpg";                  Dst = "pnb.jpg"  },
    @{ Src = "bank-of-maharashtra logo.jpg";  Dst = "bom.jpg"  }
) | ForEach-Object {
    Copy-Item "$LogoSrc\$($_.Src)" "$LogoDst\$($_.Dst)" -Force
}
Write-Host "  [LOGOS] Bank logos copied." -ForegroundColor Green
foreach ($svc in $Services) {
    Write-Host "[$i/6] Starting $($svc.Title)..." -ForegroundColor Yellow
    Start-Process powershell -ArgumentList `
        "-NoExit", `
        "-Command", `
        "& { `$host.UI.RawUI.WindowTitle = '$($svc.Title)'; Set-Location '$($svc.Dir)'; $($svc.Cmd) }"
    $i++
    Start-Sleep -Milliseconds 400   # slight stagger so ports don't race
}

Write-Host ""
Write-Host "  All 6 services launched." -ForegroundColor Green
Write-Host ""
Write-Host "    Main Website   ->  http://localhost:5173" -ForegroundColor Cyan
Write-Host "    Bank Portal    ->  http://localhost:5175  (embedded in main)" -ForegroundColor Cyan
Write-Host "    RBI Portal     ->  http://localhost:5174  (embedded in main)" -ForegroundColor Cyan
Write-Host "    Main Backend   ->  http://localhost:5001/api/health" -ForegroundColor Cyan
Write-Host "    Bank Backend   ->  http://localhost:5002/api/auth/banks" -ForegroundColor Cyan
Write-Host "    RBI Backend    ->  http://localhost:5003/api/health" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Close each titled window to stop that service." -ForegroundColor Yellow
Write-Host ""
