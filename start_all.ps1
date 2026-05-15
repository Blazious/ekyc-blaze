# KYC Command Center - Unified Startup Script

$RepoRoot = "c:\Users\mwamb\Desktop\face_matching"
$LogDir = Join-Path $RepoRoot "scratch\logs"

function Resolve-Python {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ServiceDir,
        [string[]]$Candidates = @("venv\Scripts\python.exe", "venv310\Scripts\python.exe")
    )

    foreach ($candidate in $Candidates) {
        $pythonPath = Join-Path $ServiceDir $candidate
        if (Test-Path $pythonPath) {
            return $pythonPath
        }
    }

    return "python"
}

function Start-ServiceProcess {
    param(
        [Parameter(Mandatory = $true)]
        [string]$Name,
        [Parameter(Mandatory = $true)]
        [string]$WorkingDirectory,
        [Parameter(Mandatory = $true)]
        [string]$FilePath,
        [string[]]$ArgumentList = @()
    )

    $stdoutPath = Join-Path $LogDir "$Name.out.log"
    $stderrPath = Join-Path $LogDir "$Name.err.log"

    $process = Start-Process `
        -FilePath $FilePath `
        -ArgumentList $ArgumentList `
        -WorkingDirectory $WorkingDirectory `
        -RedirectStandardOutput $stdoutPath `
        -RedirectStandardError $stderrPath `
        -PassThru

    Write-Host "Started $Name (PID $($process.Id))" -ForegroundColor Green
    return $process
}

Write-Host "Starting KYC verification stack..." -ForegroundColor Cyan
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null

$authDir = Join-Path $RepoRoot "core\auth"
$ocrDir = Join-Path $RepoRoot "doc_ocr"
$faceDir = Join-Path $RepoRoot "face-matching-system"
$orchestratorDir = Join-Path $RepoRoot "orchestrator"
$mpesaDir = Join-Path $RepoRoot "services\mpesa-parser"
$otpDir = Join-Path $RepoRoot "services\otp"
$deviceDir = Join-Path $RepoRoot "services\device-fingerprint"
$frontendDir = Join-Path $RepoRoot "frontend"

$authPython = "python"
$ocrPython = "python"
$facePython = Resolve-Python -ServiceDir $faceDir
$orchestratorPython = "python"
$mpesaPython = "python"
$otpPython = "python"
$devicePython = "python"

$null = Start-ServiceProcess -Name "auth-8010" -WorkingDirectory $authDir -FilePath $authPython -ArgumentList @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8010")
$null = Start-ServiceProcess -Name "ocr-8001" -WorkingDirectory $ocrDir -FilePath $ocrPython -ArgumentList @("api.py")
$null = Start-ServiceProcess -Name "face-8002" -WorkingDirectory $faceDir -FilePath $facePython -ArgumentList @("api.py")
$null = Start-ServiceProcess -Name "mpesa-8003" -WorkingDirectory $mpesaDir -FilePath $mpesaPython -ArgumentList @("main.py")
$null = Start-ServiceProcess -Name "otp-8004" -WorkingDirectory $otpDir -FilePath $otpPython -ArgumentList @("main.py")
$null = Start-ServiceProcess -Name "device-8005" -WorkingDirectory $deviceDir -FilePath $devicePython -ArgumentList @("main.py")
$null = Start-ServiceProcess -Name "orchestrator-8000" -WorkingDirectory $orchestratorDir -FilePath $orchestratorPython -ArgumentList @("-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", "8000")
$null = Start-ServiceProcess -Name "frontend-3000" -WorkingDirectory $frontendDir -FilePath "C:\Program Files\nodejs\npm.cmd" -ArgumentList @("run", "dev")

Write-Host "--------------------------------------------------" -ForegroundColor Gray
Write-Host "Frontend:     http://localhost:3000" -ForegroundColor Yellow
Write-Host "Auth:         http://localhost:8010" -ForegroundColor Yellow
Write-Host "Orchestrator: http://localhost:8000" -ForegroundColor Yellow
Write-Host "OCR:          http://localhost:8001" -ForegroundColor Yellow
Write-Host "Face Match:   http://localhost:8002" -ForegroundColor Yellow
Write-Host "M-Pesa:       http://localhost:8003" -ForegroundColor Yellow
Write-Host "OTP:          http://localhost:8004" -ForegroundColor Yellow
Write-Host "Device:       http://localhost:8005" -ForegroundColor Yellow
Write-Host "Logs:         $LogDir" -ForegroundColor Yellow
Write-Host "Use 'Get-Process' or Task Manager to inspect running processes." -ForegroundColor Green
Write-Host "Stop the stack by ending the started processes when you're done."
