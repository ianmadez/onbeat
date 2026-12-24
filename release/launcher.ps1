# Kept so Onbeat 1.5 and older can move to Onbeat.exe: their .bat files call this.
$Root = Split-Path $PSScriptRoot -Parent
$Exe = Join-Path $Root 'Onbeat.exe'
if (-not (Test-Path $Exe)) { Copy-Item (Join-Path $PSScriptRoot 'Onbeat.exe') $Exe }
Start-Process $Exe
