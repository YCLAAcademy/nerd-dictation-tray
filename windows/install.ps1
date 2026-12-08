# Downloads a Nerd Dictation installer from GitHub and runs it.
# In PowerShell, the latest version:
#   irm https://raw.githubusercontent.com/YCLAAcademy/nerd-dictation-tray/main/windows/install.ps1 | iex
# A specific version: each release has its own install.ps1 with the version written in,
#   irm https://github.com/YCLAAcademy/nerd-dictation-tray/releases/download/v1.1/install.ps1 | iex
# Installs for the current user only, no administrator rights needed.

param([Parameter(Position = 0)][string]$Version = $env:NERD_DICTATION_VERSION)

$ErrorActionPreference = "Stop"
$repo = "YCLAAcademy/nerd-dictation-tray"
$headers = @{ "User-Agent" = "nerd-dictation-install" }

if ($Version -and $Version -ne "latest") {
    $tag = "v" + $Version.TrimStart("v")
    Write-Host "Looking up Nerd Dictation $tag..."
    try {
        $release = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/tags/$tag" -Headers $headers
    } catch {
        Write-Host "There's no release $tag, see https://github.com/$repo/releases" -ForegroundColor Red
        return
    }
} else {
    Write-Host "Looking up the latest Nerd Dictation release..."
    $release = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest" -Headers $headers
}

$asset = $release.assets | Where-Object { $_.name -like "NerdDictation-Setup-*.exe" } | Select-Object -First 1
if (-not $asset) {
    Write-Host "Release $($release.tag_name) has no Windows installer (1.1 is the first with one)," `
        "see https://github.com/$repo/releases" -ForegroundColor Red
    return
}

$setup = Join-Path $env:TEMP $asset.name
Write-Host ("Downloading {0} ({1:N0} MB)..." -f $asset.name, ($asset.size / 1MB))
$ProgressPreference = "SilentlyContinue"  # The progress bar makes Invoke-WebRequest very slow.
Invoke-WebRequest $asset.browser_download_url -OutFile $setup
Unblock-File $setup

Write-Host "Starting the installer..."
# Wait for the installer only: Start-Process -Wait would also wait for Nerd Dictation, which the
# installer starts at the end and which keeps running in the tray.
(Start-Process $setup -PassThru).WaitForExit()
Remove-Item $setup -ErrorAction SilentlyContinue
Write-Host "Done. Open Nerd Dictation from the Start menu and press Ctrl+Alt+D to dictate."
