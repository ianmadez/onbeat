# Kept so Onbeat 1.5 and older can move to Onbeat.exe: their "Update Onbeat.bat"
# calls this. Onbeat.exe looks for updates itself.
param([Parameter(Mandatory = $true)][string]$Root)
$Exe = Join-Path $Root 'Onbeat.exe'
if (-not (Test-Path $Exe)) { Copy-Item (Join-Path $Root 'app\Onbeat.exe') $Exe }
Write-Host '  Onbeat now updates itself: look for "Update" at the top of its window.' -ForegroundColor Green
Start-Process $Exe
