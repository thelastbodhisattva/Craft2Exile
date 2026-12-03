#!/usr/bin/env bash
# Build standalone zero-prerequisite Craft2Exile v0.3.0 macOS Application Bundle (.app + .dmg).
# Run on macOS (Apple Silicon arm64 or Intel x86_64) with Rust, Python 3.11+, PyInstaller, and LuaJIT installed.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VERSION="$(python3 -c 'import craft2exile; print(craft2exile.__version__)')"
ARCH="$(uname -m)"
BUILD_TMP="$(mktemp -d /tmp/c2e-macos.XXXXXX)"
trap 'rm -rf "$BUILD_TMP"' EXIT

echo "[1/4] Compiling native Metal Zed GPUI release binary (v${VERSION}, ${ARCH})..."
CARGO_OUT="$BUILD_TMP/cargo-target"
CARGO_TARGET_DIR="$CARGO_OUT" cargo build --release --manifest-path crates/craft2exile-gpui/Cargo.toml

echo "[2/4] Freezing Python + SQLite + LuaJIT + PathOfBuilding-PoE2 sidecar via PyInstaller..."
pyinstaller --noconfirm --clean \
  --workpath "$BUILD_TMP/pyi-work" \
  --distpath "$BUILD_TMP/pyi-dist" \
  packaging/pyinstaller_server.spec

echo "[3/4] Assembling Craft2Exile.app bundle..."
APP_BUNDLE="$BUILD_TMP/Craft2Exile.app"
mkdir -p "$APP_BUNDLE/Contents/MacOS" "$APP_BUNDLE/Contents/Resources"

cp "$CARGO_OUT/release/craft2exile-gpui" "$APP_BUNDLE/Contents/MacOS/craft2exile-gpui"
chmod +x "$APP_BUNDLE/Contents/MacOS/craft2exile-gpui"
cp -R "$BUILD_TMP/pyi-dist/craft2exile-server" "$APP_BUNDLE/Contents/Resources/craft2exile-server"
chmod +x "$APP_BUNDLE/Contents/Resources/craft2exile-server/craft2exile-server"

cat > "$APP_BUNDLE/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleDisplayName</key>
  <string>Craft2Exile</string>
  <key>CFBundleExecutable</key>
  <string>craft2exile-gpui</string>
  <key>CFBundleIdentifier</key>
  <string>io.craft2exile.workbench</string>
  <key>CFBundleName</key>
  <string>Craft2Exile</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleShortVersionString</key>
  <string>${VERSION}</string>
  <key>CFBundleVersion</key>
  <string>${VERSION}</string>
  <key>NSHighResolutionCapable</key>
  <true/>
</dict>
</plist>
PLIST

if command -v codesign >/dev/null 2>&1; then
  codesign --force --deep --sign - "$APP_BUNDLE"
fi

echo "[4/4] Packaging dist/Craft2Exile-${VERSION}-macos-${ARCH}.dmg..."
mkdir -p "$ROOT/dist"
DMG_PATH="$ROOT/dist/Craft2Exile-${VERSION}-macos-${ARCH}.dmg"
rm -f "$DMG_PATH"
ln -s /Applications "$BUILD_TMP/Applications"
hdiutil create -volname "Craft2Exile ${VERSION}" \
  -srcfolder "$APP_BUNDLE" \
  -ov -format UDZO "$DMG_PATH"

ls -lh "$DMG_PATH"
