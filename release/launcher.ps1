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
    # Everything below checks for what's already on this PC and only
    # downloads what's missing.

    # ── uv (installs Python and packages, no admin rights needed) ─────────
    $uv = Join-Path $Tools 'uv\uv.exe'
    $ownUv = $true
    if (-not (Test-Path $uv)) {
        $systemUv = Get-Command uv -ErrorAction SilentlyContinue
        if ($systemUv) {
            $uv = $systemUv.Source
            $ownUv = $false
            Ok 'Found uv on this PC, using it.'
        } else {
            Say 'First run: getting the installer helper (about 20 MB)...'
            $zip = Join-Path $env:TEMP 'onbeat-uv.zip'
            Fetch 'https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip' $zip
            Expand-Archive $zip (Join-Path $Tools 'uv') -Force
            Remove-Item $zip -Force
        }
    }

    # ── ffmpeg (the video engine) ──────────────────────────────────────────
    $ffDir = Join-Path $Tools 'ffmpeg'
    $ffmpeg = Join-Path $ffDir 'ffmpeg.exe'
    $ffprobe = Join-Path $ffDir 'ffprobe.exe'
    $systemFf = Get-Command ffmpeg -ErrorAction SilentlyContinue
    $systemFp = Get-Command ffprobe -ErrorAction SilentlyContinue
    if (-not (Test-Path $ffmpeg) -and $systemFf -and $systemFp) {
        $ffmpeg = $systemFf.Source
        $ffprobe = $systemFp.Source
        $ffDir = Split-Path $ffmpeg -Parent
        Ok 'Found ffmpeg on this PC, using it.'
    } elseif (-not (Test-Path $ffmpeg)) {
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

    # Already have a Python that runs Onbeat (e.g. a dev venv)? Point to it with
    # ONBEAT_PYTHON or python-path.txt next to "Start Onbeat.bat" and setup is
    # skipped entirely, after checking it really has what Onbeat needs.
    $existing = $env:ONBEAT_PYTHON
    $pathFile = Join-Path $Root 'python-path.txt'
    if (-not $existing -and (Test-Path $pathFile)) { $existing = (Get-Content $pathFile -Raw).Trim().Trim('"') }
    $useExisting = $false
    if ($existing) {
        if (Test-Path $existing) {
            & $existing -c "import torch, torchaudio, whisperx, demucs, librosa, faster_whisper, fastapi, uvicorn, fontTools, yt_dlp" *> $null
            if ($LASTEXITCODE -eq 0) {
                $py = $existing
                $useExisting = $true
                Ok "Using your existing Python setup: $existing (nothing to download)."
            } else {
                Say "Your Python at $existing is missing some of Onbeat's packages, so setting up Onbeat's own instead."
            }
        } else {
            Say "python-path points to $existing, which doesn't exist. Setting up Onbeat's own Python instead."
        }
    }

    if (-not $useExisting -and (-not (Test-Path $py) -or $have -ne $want)) {
        $env:UV_PYTHON_INSTALL_DIR = Join-Path $Runtime 'python'
        # Our own uv gets a private cache we can delete after setup. A uv that
        # was already on the PC keeps its shared cache, so any packages already
        # downloaded on this machine are reused instead of downloaded again.
        if ($ownUv) { $env:UV_CACHE_DIR = Join-Path $Runtime 'cache' }
        $env:UV_LINK_MODE = 'copy'   # OneDrive/Dropbox folders don't support hardlinks

        & $uv python find $PythonVersion *> $null
        if ($LASTEXITCODE -eq 0) { Ok "Found Python $PythonVersion on this PC, using it." }
        else { Say "Installing Python $PythonVersion (about 60 MB)..." }
        & $uv venv $venv --python $PythonVersion --allow-existing --quiet; Check 'Creating the Python environment'

        if ($have) { Say 'Checking packages: only missing or changed ones get downloaded.' }

        $index = "https://download.pytorch.org/whl/$flavour"
        $gpuNote = if ($flavour -eq 'cpu') { 'no NVIDIA GPU found, using CPU, about 1 GB' } else { 'NVIDIA GPU found, about 3.5 GB' }
        if ($have) { Say "Checking the audio AI engine ($flavour)..." }
        else { Say "Installing the audio AI engine ($gpuNote). One time only, grab a drink..." }
        & $uv pip install --python $py @TorchPins --index-url $index; Check 'Installing PyTorch'

        Say 'Installing the rest of Onbeat...'
        # The lock is a freeze of a known-good environment. Some packages
        # (whisperx, pyannote) declare torch>=2.8 but run fine on the pinned 2.6,
        # so install the exact set without re-resolving; every dependency is listed.
        & $uv pip install --python $py --no-deps -r $req; Check 'Installing Onbeat packages'
        & $uv pip install --python $py --no-deps -r $reqNoDeps; Check 'Installing the lyric reader'

        Set-Content -Path $stamp -Value $want
        # Our private download cache is only needed during install: free ~2 GB.
        if ($ownUv) {
            & $uv cache clean --quiet 2>$null
            Remove-Item (Join-Path $Runtime 'cache') -Recurse -Force -ErrorAction SilentlyContinue
        }
        Ok 'Setup finished. It will not run again unless an update changes the packages.'
        Say 'Your first song also downloads the lyric and vocal AI models (about 1 GB, once).'
    }

    # ── run ────────────────────────────────────────────────────────────────
    $env:ONBEAT_STORAGE = $Storage
    $env:ONBEAT_FFMPEG = $ffmpeg
    $env:ONBEAT_FFPROBE = $ffprobe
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
