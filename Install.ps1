$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitOperatingSystem) { throw 'Windows x64 required' }
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'Install Microsoft App Installer (winget) first.' }
function Install-Package($id) {
    & winget install --id $id --exact --source winget
    if ($LASTEXITCODE -ne 0) { throw "winget failed: $id ($LASTEXITCODE)" }
}
if (-not (Get-Command py -ErrorAction SilentlyContinue)) { Install-Package 'Python.Python.3.12' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) { Install-Package 'Gyan.FFmpeg' }
Write-Host 'Installation finished. Open a new console or sign out/in to refresh PATH. Run Start.cmd.'
