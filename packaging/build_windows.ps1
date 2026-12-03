# Build standalone zero-prerequisite Craft2Exile v0.3.0 Windows x86_64 bundle (.exe + .zip).
# Run on Windows x86_64 (MSVC toolchain) with Rust, Python 3.11+, PyInstaller, and LuaJIT on PATH.
$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

$Version = python -c "import craft2exile; print(craft2exile.__version__)"
$StageDir = Join-Path $env:TEMP "Craft2Exile-$Version-windows-x86_64"
$PyiWork = Join-Path $env:TEMP "c2e-pyi-work"
$PyiDist = Join-Path $env:TEMP "c2e-pyi-dist"

if (Test-Path $StageDir) { Remove-Item -Recurse -Force $StageDir }
if (Test-Path $PyiWork)  { Remove-Item -Recurse -Force $PyiWork }
if (Test-Path $PyiDist)  { Remove-Item -Recurse -Force $PyiDist }

$CargoOut = Join-Path $env:TEMP "c2e-cargo-target"
$env:CARGO_TARGET_DIR = $CargoOut

Write-Host "[1/4] Compiling native DirectX12 Zed GPUI release binary (v$Version)..."
cargo build --release --manifest-path crates/craft2exile-gpui/Cargo.toml
if ($LASTEXITCODE -ne 0) { throw "cargo build failed with exit code $LASTEXITCODE" }

Write-Host "[2/4] Freezing Python + SQLite + LuaJIT + PathOfBuilding-PoE2 sidecar via PyInstaller..."
pyinstaller --noconfirm --clean `
  --workpath $PyiWork `
  --distpath $PyiDist `
  packaging/pyinstaller_server.spec
if ($LASTEXITCODE -ne 0) { throw "pyinstaller failed with exit code $LASTEXITCODE" }

Write-Host "[3/4] Assembling standalone Windows bundle directory..."
New-Item -ItemType Directory -Force -Path $StageDir | Out-Null
Copy-Item (Join-Path $CargoOut "release\craft2exile-gpui.exe") -Destination (Join-Path $StageDir "Craft2Exile.exe")
Copy-Item -Recurse (Join-Path $PyiDist "craft2exile-server") -Destination (Join-Path $StageDir "craft2exile-server")

Write-Host "[4/4] Packaging dist\Craft2Exile-$Version-windows-x86_64.zip..."
$DistDir = Join-Path $Root "dist"
New-Item -ItemType Directory -Force -Path $DistDir | Out-Null
$ZipPath = Join-Path $DistDir "Craft2Exile-$Version-windows-x86_64.zip"
if (Test-Path $ZipPath) { Remove-Item -Force $ZipPath }
Compress-Archive -Path $StageDir -DestinationPath $ZipPath

Get-Item $ZipPath | Select-Object FullName, Length
