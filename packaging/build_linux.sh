#!/usr/bin/env bash
# Build standalone zero-prerequisite Craft2Exile v0.3.0 desktop artifacts on Linux:
#   1. dist/Craft2Exile-0.3.0-linux-x86_64.tar.gz  (portable desktop directory)
#   2. dist/Craft2Exile-0.3.0-linux-x86_64.bin     (single-file self-extracting executable, FUSE-free)
#   3. dist/Craft2Exile-0.3.0-linux-x86_64.AppImage (additionally built if appimagetool is installed)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export PATH="$HOME/.cargo/bin:$PATH"
VERSION="$(python3 -c 'import craft2exile; print(craft2exile.__version__)')"
ARCH="$(uname -m)"
STAGE_ROOT="/tmp/c2e-pkg-linux-${VERSION}"
CARGO_OUT="/tmp/c2e-cargo-target"
PYI_WORK="/tmp/c2e-pyi-work"
PYI_DIST="/tmp/c2e-pyi-dist"

echo "[1/5] Building native Rust Zed GPUI release binary (v${VERSION})..."
CARGO_TARGET_DIR="$CARGO_OUT" cargo build --release --manifest-path crates/craft2exile-gpui/Cargo.toml
mkdir -p bin
cp "$CARGO_OUT/release/craft2exile-gpui" bin/craft2exile-gpui

echo "[2/5] Freezing Python + SQLite + LuaJIT + PathOfBuilding-PoE2 sidecar via PyInstaller..."
rm -rf "$PYI_WORK" "$PYI_DIST" "$STAGE_ROOT"
pyinstaller --noconfirm --clean \
  --workpath "$PYI_WORK" \
  --distpath "$PYI_DIST" \
  packaging/pyinstaller_server.spec

APP_DIR="$STAGE_ROOT/Craft2Exile-${VERSION}-linux-${ARCH}"
mkdir -p "$APP_DIR"
cp "$CARGO_OUT/release/craft2exile-gpui" "$APP_DIR/craft2exile-gpui"
chmod +x "$APP_DIR/craft2exile-gpui"
cp -a "$PYI_DIST/craft2exile-server" "$APP_DIR/craft2exile-server"
chmod +x "$APP_DIR/craft2exile-server/craft2exile-server"
if [ -f "$APP_DIR/craft2exile-server/_internal/bin/luajit" ]; then
  chmod +x "$APP_DIR/craft2exile-server/_internal/bin/luajit"
fi

cat > "$APP_DIR/Craft2Exile" <<'LAUNCHER'
#!/usr/bin/env bash
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export CRAFT2EXILE_SERVER_BIN="$HERE/craft2exile-server/craft2exile-server"
export CRAFT2EXILE_RUNTIME_ROOT="$HERE/craft2exile-server/_internal"
exec "$HERE/craft2exile-gpui" "$@"
LAUNCHER
chmod +x "$APP_DIR/Craft2Exile"

cat > "$APP_DIR/craft2exile.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Craft2Exile
Comment=Neuro-Symbolic Path of Exile 2 GPUI Workbench (v${VERSION})
Exec=Craft2Exile
Terminal=false
Categories=Game;Utility;
DESKTOP

echo "[3/5] Creating portable archive dist/Craft2Exile-${VERSION}-linux-${ARCH}.tar.gz..."
mkdir -p "$ROOT/dist"
TAR_PATH="$ROOT/dist/Craft2Exile-${VERSION}-linux-${ARCH}.tar.gz"
SFX_PATH="$ROOT/dist/Craft2Exile-${VERSION}-linux-${ARCH}.bin"
rm -f "$TAR_PATH" "$SFX_PATH"
tar -C "$STAGE_ROOT" -czf "$TAR_PATH" "Craft2Exile-${VERSION}-linux-${ARCH}"

echo "[4/5] Building single-file self-extracting executable dist/Craft2Exile-${VERSION}-linux-${ARCH}.bin..."
PAYLOAD_SHA="$(sha256sum "$TAR_PATH" | awk '{print substr($1,1,12)}')"

cat > "$SFX_PATH" <<SFX_HEADER
#!/usr/bin/env bash
# Craft2Exile v${VERSION} Single-File Standalone Desktop Executable (Linux ${ARCH})
# Zero-prerequisite launcher: requires NO repo, NO Python, NO LuaJIT, and NO FUSE.
set -euo pipefail

CACHE_BASE="\${XDG_CACHE_HOME:-\$HOME/.cache}/craft2exile"
DEST_DIR="\$CACHE_BASE/runtime-${VERSION}-${PAYLOAD_SHA}"
APP_SUBDIR="\$DEST_DIR/Craft2Exile-${VERSION}-linux-${ARCH}"

if [ ! -x "\$APP_SUBDIR/craft2exile-gpui" ]; then
  mkdir -p "\$DEST_DIR.tmp.\$\$"
  ARCHIVE_LINE="\$(awk '/^__CRAFT2EXILE_PAYLOAD_BELOW__\$/ {print NR + 1; exit 0; }' "\$0")"
  tail -n +"\$ARCHIVE_LINE" "\$0" | tar -xz -C "\$DEST_DIR.tmp.\$\$"
  rm -rf "\$DEST_DIR"
  mv "\$DEST_DIR.tmp.\$\$" "\$DEST_DIR"
fi

export CRAFT2EXILE_SERVER_BIN="\$APP_SUBDIR/craft2exile-server/craft2exile-server"
export CRAFT2EXILE_RUNTIME_ROOT="\$APP_SUBDIR/craft2exile-server/_internal"
exec "\$APP_SUBDIR/craft2exile-gpui" "\$@"
__CRAFT2EXILE_PAYLOAD_BELOW__
SFX_HEADER

cat "$TAR_PATH" >> "$SFX_PATH"
chmod +x "$SFX_PATH"

if command -v appimagetool >/dev/null 2>&1; then
  echo "[5/5] Building AppImage via appimagetool..."
  APPIMAGE_STAGE="$STAGE_ROOT/Craft2Exile.AppDir"
  mkdir -p "$APPIMAGE_STAGE/usr/bin" "$APPIMAGE_STAGE/usr/lib"
  cp "$APP_DIR/craft2exile-gpui" "$APPIMAGE_STAGE/usr/bin/craft2exile-gpui"
  cp -a "$APP_DIR/craft2exile-server" "$APPIMAGE_STAGE/usr/lib/craft2exile-server"
  cp "$APP_DIR/craft2exile.desktop" "$APPIMAGE_STAGE/craft2exile.desktop"
  ln -sf usr/bin/craft2exile-gpui "$APPIMAGE_STAGE/AppRun"
  ARCH="$ARCH" appimagetool "$APPIMAGE_STAGE" "$ROOT/dist/Craft2Exile-${VERSION}-linux-${ARCH}.AppImage"
else
  echo "[5/5] appimagetool not present; FUSE-free single-file .bin + .tar.gz artifacts complete."
fi

ls -lh "$TAR_PATH" "$SFX_PATH"
