# Onbeat updater (end users). Called by "Update Onbeat.bat", which runs a
# copy of this script from %TEMP% so the app\ folder can be swapped safely.
#
# Usage: update.ps1 -Root <Onbeat folder>
# Replaces app\ (and the two .bat files) with the latest GitHub release.
# Never touches storage\ (your projects), tools\ or runtime\.

param([Parameter(Mandatory = $true)][string]$Root)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

$Repo = 'ianmadez/onbeat'
$App = Join-Path $Root 'app'

function Say([string]$msg) { Write-Host "  $msg" -ForegroundColor Cyan }

try {
    $current = if (Test-Path (Join-Path $App 'VERSION')) { (Get-Content (Join-Path $App 'VERSION') -Raw).Trim() } else { '0.0.0' }
    Say "You have Onbeat $current. Checking for updates..."

    $release = Invoke-RestMethod "https://api.github.com/repos/$Repo/releases/latest" -Headers @{ 'User-Agent' = 'Onbeat-updater' }
    $latest = $release.tag_name.TrimStart('v')
    if ([version]$latest -le [version]$current) {
        Write-Host "  You're on the latest version ($current)." -ForegroundColor Green
        exit 0
    }

    # A running Onbeat keeps its files open, so the swap below would fail.
    $port = if ($env:ONBEAT_PORT) { $env:ONBEAT_PORT } else { '8000' }
    $open = try { (Invoke-WebRequest "http://127.0.0.1:$port/api/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false }
    if ($open) { throw 'Onbeat is still open. Close its window, then run the update again.' }

    $asset = $release.assets | Where-Object { $_.name -eq 'Onbeat.zip' } | Select-Object -First 1
    if (-not $asset) { throw "Release $latest has no Onbeat.zip." }

    Say "Downloading Onbeat $latest..."
    $zip = Join-Path $env:TEMP 'onbeat-update.zip'
    $tmp = Join-Path $env:TEMP 'onbeat-update'
    Invoke-WebRequest $asset.browser_download_url -OutFile $zip -UseBasicParsing
    if (Test-Path $tmp) { Remove-Item $tmp -Recurse -Force }
    Expand-Archive $zip $tmp -Force
    $new = Join-Path $tmp 'Onbeat'
    if (-not (Test-Path (Join-Path $new 'app\VERSION'))) { throw 'The downloaded update looks incomplete.' }

    Say 'Installing...'
    $old = Join-Path $Root 'app.old'
    if (Test-Path $old) { Remove-Item $old -Recurse -Force }
    Rename-Item $App 'app.old'
    try {
        Move-Item (Join-Path $new 'app') $App
    } catch {
        Rename-Item $old 'app'   # put the old version back
        throw
    }
    Copy-Item (Join-Path $new '*.bat'), (Join-Path $new '*.txt') $Root -Force -ErrorAction SilentlyContinue
    Remove-Item $old, $zip, $tmp -Recurse -Force

    Write-Host "  Updated to Onbeat $latest. Start it with 'Start Onbeat'." -ForegroundColor Green
    Write-Host '  (If packages changed, the next start reinstalls them automatically.)' -ForegroundColor DarkGray
}
catch {
    Write-Host "  Update failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host '  Your current version is unchanged.' -ForegroundColor Yellow
    exit 1
}
