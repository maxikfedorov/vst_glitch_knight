#!/usr/bin/env bash
# Build the Glitch Knight Windows x64 release artefacts.
#
# Produces, inside dist/:
#   1. GlitchKnight_v${VERSION}_Windows_x64_Setup.exe   (NSIS Modern UI 2)
#   2. GlitchKnight_v${VERSION}_Windows_x64_Portable.zip (VST3 bundle + standalone)
#   3. SHA256SUMS.txt                              (verified with sha256sum -c)
#
# The script is idempotent: staging lives in .temp/release_staging and is
# rebuilt from scratch on every run. It does not build the binaries unless
# --build is passed, so packaging can be re-run without a full cross-build.
#
# Usage:
#   src/scripts/build_release_artifacts.sh [--build] [--version 1.0.0]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
DEFAULT_VERSION="$(sed -n 's/^project(GlitchKnight VERSION \([0-9][0-9.]*\).*/\1/p' \
  "$ROOT/CMakeLists.txt" | head -1)"
VERSION="${DEFAULT_VERSION:-1.1.0}"
DO_BUILD=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --build) DO_BUILD=1; shift ;;
    --version) VERSION="$2"; shift 2 ;;
    -h|--help)
      echo "usage: $0 [--build] [--version X.Y.Z]"
      exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

DIST="$ROOT/dist"
STAGE="$ROOT/.temp/release_staging"
BUILD_WIN="$ROOT/build_win"
VST_SRC="$BUILD_WIN/GlitchKnight_artefacts/Release/VST3/Glitch Knight.vst3/Contents/x86_64-win/Glitch Knight.vst3"
EXE_SRC="$BUILD_WIN/GlitchKnight_artefacts/Release/Standalone/Glitch Knight.exe"
NSI="$ROOT/installer/glitch_knight_installer.nsi"
LICENSE="$ROOT/LICENSE"

SETUP="$DIST/GlitchKnight_v${VERSION}_Windows_x64_Setup.exe"
PORTABLE="$DIST/GlitchKnight_v${VERSION}_Windows_x64_Portable.zip"
SUMS="$DIST/SHA256SUMS.txt"

command -v makensis >/dev/null || { echo "ERROR: makensis (NSIS) not found" >&2; exit 3; }
command -v zip      >/dev/null || { echo "ERROR: zip not found" >&2; exit 3; }
command -v unzip    >/dev/null || { echo "ERROR: unzip not found" >&2; exit 3; }
command -v sha256sum >/dev/null || { echo "ERROR: sha256sum not found" >&2; exit 3; }

if [[ "$DO_BUILD" -eq 1 ]]; then
  echo "==> Building Windows x64 VST3 + Standalone"
  cmake --build "$BUILD_WIN" --target GlitchKnight_VST3 GlitchKnight_Standalone \
    -j"$(nproc)"
fi

for f in "$VST_SRC" "$EXE_SRC" "$NSI" "$LICENSE"; do
  [[ -f "$f" ]] || { echo "ERROR: missing required file: $f" >&2; exit 4; }
done

echo "==> Staging release tree"
rm -rf "$STAGE"
mkdir -p "$STAGE/portable/GlitchKnight.vst3/Contents/x86_64-win"
cp "$VST_SRC" "$STAGE/portable/GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3"
cp "$EXE_SRC" "$STAGE/portable/Glitch Knight.exe"
cp "$LICENSE" "$STAGE/portable/LICENSE"

cat > "$STAGE/portable/INSTALL_PORTABLE.txt" <<'TXT'
Glitch Knight by FEDOROV — Portable install
1. Copy the GlitchKnight.vst3 folder into C:\Program Files\Common Files\VST3\ (or %LOCALAPPDATA%\Programs\Common\VST3\ for a per-user install).
2. Copy "Glitch Knight.exe" anywhere you like for the standalone application.
3. Rescan plug-ins in your DAW and insert Glitch Knight on the DI track before the amp sim / cab IR.
TXT

# A cleanly-named bundle for NSIS (same payload as the portable folder).
mkdir -p "$STAGE/bundle/GlitchKnight.vst3/Contents/x86_64-win"
cp "$VST_SRC" "$STAGE/bundle/GlitchKnight.vst3/Contents/x86_64-win/GlitchKnight.vst3"
cp "$LICENSE" "$STAGE/bundle/GlitchKnight.vst3/LICENSE"

echo "==> Building NSIS Setup.exe"
mkdir -p "$DIST"
rm -f "$SETUP"
makensis -V2 \
  -DVERSION="$VERSION" \
  -DPRODUCT_NAME="Glitch Knight" \
  -DPUBLISHER="Fedorov Audio" \
  -DSRC_VST3="$STAGE/bundle/GlitchKnight.vst3" \
  -DSRC_EXE="$EXE_SRC" \
  -DOUTFILE="$SETUP" \
  "$NSI"

echo "==> Building Portable.zip"
rm -f "$PORTABLE"
(
  cd "$STAGE/portable"
  zip -9 -r -q "$PORTABLE" .
)

echo "==> Writing SHA256SUMS.txt"
rm -f "$SUMS"
(
  cd "$DIST"
  sha256sum "$(basename "$SETUP")" "$(basename "$PORTABLE")" > "$SUMS"
)
(
  cd "$DIST"
  sha256sum -c "$SUMS"
)

echo "==> Portable.zip contents"
unzip -l "$PORTABLE"

echo "==> Release artefacts"
ls -l "$SETUP" "$PORTABLE" "$SUMS"
cat "$SUMS"
