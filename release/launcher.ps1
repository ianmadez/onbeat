# Onbeat launcher (end users). Called by "Start Onbeat.bat".
#
# First run: downloads uv (Python installer) + ffmpeg into tools\, installs
# Python and Onbeat's packages into runtime\, then starts the app.
# Every run after: starts the app and opens the browser.
#
# Folder layout next to this script's parent:
#   app\       Onbeat itself (replaced by updates)
#   tools\     uv + ffmpeg (downloaded once)
#   runtime\   Python + packages (reinstalled only when requirements change)
#   storage\   your songs, renders, fonts (never touched by updates)
#
# Overrides: ONBEAT_TORCH=cpu|cu124 forces the PyTorch build; ONBEAT_PORT;
# ONBEAT_NO_BROWSER=1 skips opening the browser (used by tests).

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'   # Invoke-WebRequest is 10x faster without the progress bar
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$App = $PSScriptRoot
$Root = Split-Path $App -Parent
$Tools = Join-Path $Root 'tools'
$Runtime = Join-Path $Root 'runtime'
$Storage = Join-Path $Root 'storage'
$Port = if ($env:ONBEAT_PORT) { $env:ONBEAT_PORT } else { '8000' }
$Url = "http://127.0.0.1:$Port"
$PythonVersion = '3.13'
$TorchPins = @('torch==2.6.0', 'torchaudio==2.6.0', 'torchvision==0.21.0')

function Say([string]$msg) { Write-Host "  $msg" -ForegroundColor Cyan }
function Ok([string]$msg) { Write-Host "  $msg" -ForegroundColor Green }

function Fetch([string]$url, [string]$out) {
    Invoke-WebRequest -Uri $url -OutFile $out -UseBasicParsing -Headers @{ 'User-Agent' = 'Onbeat-launcher' }
}

function Check([string]$what) {
    if ($LASTEXITCODE -ne 0) { throw "$what failed (exit code $LASTEXITCODE)." }
}

function Test-Health {
    try { (Invoke-WebRequest "$Url/api/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false }
}

Write-Host ''
Write-Host '  onbeat' -ForegroundColor White
Write-Host '  ------' -ForegroundColor DarkGray

# Already running? Just open it.
if (Test-Health) {
    Ok 'Onbeat is already running. Opening it...'
    Start-Process $Url
    exit 0
}

New-Item -ItemType Directory -Force -Path $Tools, $Runtime, $Storage | Out-Null

try {
    # ── uv (installs Python and packages, no admin rights needed) ─────────
    $uv = Join-Path $Tools 'uv\uv.exe'
    if (-not (Test-Path $uv)) {
        Say 'First run: getting the installer helper (about 20 MB)...'
        $zip = Join-Path $env:TEMP 'onbeat-uv.zip'
        Fetch 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' $zip
        Expand-Archive $zip (Join-Path $Tools 'uv') -Force
        Remove-Item $zip -Force
    }

    # ── ffmpeg (the video engine) ──────────────────────────────────────────
    $ffDir = Join-Path $Tools 'ffmpeg'
    $ffmpeg = Join-Path $ffDir 'ffmpeg.exe'
    if (-not (Test-Path $ffmpeg)) {
        Say 'First run: getting the video engine, ffmpeg (about 90 MB)...'
        $zip = Join-Path $env:TEMP 'onbeat-ffmpeg.zip'
        $tmp = Join-Path $env:TEMP 'onbeat-ffmpeg'
        Fetch 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' $zip
        if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
        Expand-Archive $zip $tmp -Force
        New-Item -ItemType Directory -Force -Path $ffDir | Out-Null
        Get-ChildItem $tmp -Recurse -Include 'ffmpeg.exe', 'ffprobe.exe' | Copy-Item -Destination $ffDir -Force
        Remove-Item $zip, $tmp -Recurse -Force
    }

    # ── Python + packages (only when requirements or GPU flavour change) ───
    $flavour = $env:ONBEAT_TORCH
    if (-not $flavour) {
        $flavour = if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) { 'cu124' } else { 'cpu' }
    }
    $req = Join-Path $App 'requirements.release.txt'
    $reqNoDeps = Join-Path $App 'requirements.nodeps.txt'
    $want = "$((Get-FileHash $req).Hash)|$((Get-FileHash $reqNoDeps).Hash)|$flavour|$PythonVersion"
    $stamp = Join-Path $Runtime 'installed.txt'
    $venv = Join-Path $Runtime 'venv'
    $py = Join-Path $venv 'Scripts\python.exe'
    $have = if (Test-Path $stamp) { (Get-Content $stamp -Raw).Trim() } else { '' }

    if (-not (Test-Path $py) -or $have -ne $want) {
        $env:UV_PYTHON_INSTALL_DIR = Join-Path $Runtime 'python'
        $env:UV_CACHE_DIR = Join-Path $Runtime 'cache'
        $env:UV_LINK_MODE = 'copy'   # OneDrive/Dropbox folders don't support hardlinks
        Say "Installing Python $PythonVersion..."
        & $uv venv $venv --python $PythonVersion --allow-existing --quiet; Check 'Creating the Python environment'

        $index = "https://download.pytorch.org/whl/$flavour"
        $gpuNote = if ($flavour -eq 'cpu') { 'no NVIDIA GPU found, using CPU' } else { 'NVIDIA GPU found' }
        Say "Installing the audio AI engine ($gpuNote). This is the big one, 1-3 GB, one time only..."
        & $uv pip install --python $py @TorchPins --index-url $index; Check 'Installing PyTorch'

        Say 'Installing the rest of Onbeat...'
        # The lock is a freeze of a known-good environment. Some packages
        # (whisperx, pyannote) declare torch>=2.8 but run fine on the pinned 2.6,
        # so install the exact set without re-resolving; every dependency is listed.
        & $uv pip install --python $py --no-deps -r $req; Check 'Installing Onbeat packages'
        & $uv pip install --python $py --no-deps -r $reqNoDeps; Check 'Installing the lyric reader'

        Set-Content -Path $stamp -Value $want
        Ok 'Setup finished. It will not run again unless Onbeat updates its packages.'
    }

    # ── run ────────────────────────────────────────────────────────────────
    $env:ONBEAT_STORAGE = $Storage
    $env:ONBEAT_FFMPEG = $ffmpeg
    $env:ONBEAT_FFPROBE = Join-Path $ffDir 'ffprobe.exe'
    $env:PATH = "$ffDir;$env:PATH"   # yt-dlp also looks for ffmpeg on PATH

    Say 'Starting Onbeat...'
    $server = Start-Process -FilePath $py -NoNewWindow -PassThru `
        -WorkingDirectory (Join-Path $App 'backend') `
        -ArgumentList '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1', '--port', $Port, '--log-level', 'warning'

    $ready = $false
    for ($i = 0; $i -lt 90; $i++) {
        if ($server.HasExited) { throw 'The Onbeat server stopped while starting. See the messages above.' }
        if (Test-Health) { $ready = $true; break }
        Start-Sleep -Seconds 1
    }
    if (-not $ready) { throw "Onbeat didn't answer after 90 seconds." }

    Ok "Onbeat is running at $Url"
    Write-Host '  Keep this window open while you use Onbeat. Close it to quit.' -ForegroundColor DarkGray
    if (-not $env:ONBEAT_NO_BROWSER) { Start-Process $Url }
    Wait-Process -Id $server.Id
}
catch {
    Write-Host ''
    Write-Host "  Something went wrong: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host '  Check your internet connection and try again. If it keeps happening,' -ForegroundColor Yellow
    Write-Host '  report it at https://github.com/ianmadez/onbeat/issues (copy the text above).' -ForegroundColor Yellow
    exit 1
}
