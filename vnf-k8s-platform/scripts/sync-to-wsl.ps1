$ErrorActionPreference = "Stop"
$OutputEncoding = [System.Text.UTF8Encoding]::new($false)

$SourceDir = Split-Path -Parent $PSScriptRoot
$WslTargetUnc = "\\wsl.localhost\Ubuntu\home\tranvuong101\vnf-k8s-platform"

Write-Host "[1/3] Creating target directory in WSL2: $WslTargetUnc"
if (-not (Test-Path $WslTargetUnc)) {
    New-Item -ItemType Directory -Path $WslTargetUnc -Force | Out-Null
}

Write-Host "[2/3] Mirroring files via robocopy..."
$robocopyArgs = @(
    $SourceDir,
    $WslTargetUnc,
    "/MIR",
    "/XD", ".git", "__pycache__",
    "/R:2", "/W:1",
    "/NFL", "/NDL", "/NJH", "/NJS", "/NP"
)
& robocopy @robocopyArgs | Out-Null
if ($LASTEXITCODE -ge 8) {
    throw "Robocopy failed with exit code $LASTEXITCODE"
}

Write-Host "[3/3] Normalizing LF line endings and +x permissions inside WSL2..."
$wslCmd = @'
set -euo pipefail
TARGET="/home/tranvuong101/vnf-k8s-platform"
find "$TARGET" -type f \( -name "*.sh" -o -name "*.py" -o -name "*.yaml" -o -name "*.yml" -o -name "*.cfg" -o -name "Dockerfile" -o -name "*.md" -o -name "*.csv" \) -exec sed -i -e 's/\r$//' -e '1s/^\xEF\xBB\xBF//' {} +
find "$TARGET" -type f -name "*.sh" -exec chmod +x {} +
chown -R tranvuong101:tranvuong101 "$TARGET"
echo "Synced successfully to $TARGET"
'@

$wslCmd.Replace("`r`n", "`n") | wsl -d Ubuntu -u root --cd ~ -- bash -s
if ($LASTEXITCODE -ne 0) {
    throw "WSL normalization failed with exit code $LASTEXITCODE"
}
