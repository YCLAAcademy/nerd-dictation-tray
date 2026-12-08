# Downloads the latest Nerd Dictation installer from GitHub and runs it.
# In PowerShell:
#   irm https://raw.githubusercontent.com/YCLAAcademy/nerd-dictation-tray/main/windows/install.ps1 | iex
# Installs for the current user only, no administrator rights needed.

$ErrorActionPreference = "Stop"
$repo = "YCLAAcademy/nerd-dictation-tray"

Write-Host "Looking up the latest Nerd Dictation release..."
$release = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest" -Headers @{ "User-Agent" = "nerd-dictation-install" }
$asset = $release.assets | Where-Object { $_.name -like "NerdDictation-Setup-*.exe" } | Select-Object -First 1
if (-not $asset) {
    Write-Host "Release $($release.tag_name) has no Windows installer, see https://github.com/$repo/releases" -ForegroundColor Red
    return
}

$setup = Join-Path $env:TEMP $asset.name
Write-Host ("Downloading {0} ({1:N0} MB)..." -f $asset.name, ($asset.size / 1MB))
$ProgressPreference = "SilentlyContinue"  # The progress bar makes Invoke-WebRequest very slow.
Invoke-WebRequest $asset.browser_download_url -OutFile $setup
Unblock-File $setup

Write-Host "Starting the installer..."
Start-Process $setup -Wait
Remove-Item $setup -ErrorAction SilentlyContinue
Write-Host "Done. Open Nerd Dictation from the Start menu and press Ctrl+Alt+D to dictate."
