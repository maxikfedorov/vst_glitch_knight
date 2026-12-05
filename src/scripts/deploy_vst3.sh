#!/usr/bin/env bash
# Deploy Glitch Knight VST3 to Windows.
# Default: per-user VST3 folder. --system: machine-wide Program Files (checks Ableton).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SRC_DEFAULT="$ROOT/build_win/GlitchKnight_artefacts/Release/VST3/Glitch Knight.vst3"
SRC="${SRC:-$SRC_DEFAULT}"
MODE="user"

for arg in "$@"; do
  case "$arg" in
    --system) MODE="system" ;;
    --help|-h) echo "usage: $0 [--system]"; exit 0 ;;
    *) echo "unknown arg: $arg"; exit 2 ;;
  esac
done

if [[ ! -f "$SRC/Contents/x86_64-win/Glitch Knight.vst3" ]]; then
  echo "ERROR: VST3 bundle not found at: $SRC" >&2
  exit 3
fi

WIN_USER="${WIN_USER:-maxik}"
if [[ "$MODE" == "system" ]]; then
  DEST_BASE="/mnt/c/Program Files/Common Files/VST3"
  if command -v powershell.exe >/dev/null 2>&1; then
    if powershell.exe -NoProfile -Command \
      "if (Get-Process -Name 'Ableton Live*' -ErrorAction SilentlyContinue) { exit 1 } else { exit 0 }"; then
      :
    else
      echo "ERROR: Ableton Live is running; close it before --system deploy." >&2
      exit 4
    fi
  fi
else
  DEST_BASE="/mnt/c/Users/$WIN_USER/AppData/Local/Programs/Common/VST3"
fi

DEST="$DEST_BASE/GlitchKnight.vst3"
echo "Deploying: $SRC"
echo "        -> $DEST"

if [[ "$MODE" == "system" ]]; then
  # Program Files requires an elevated Windows process (WSL root is not enough).
  WIN_SRC=$(wslpath -w "$SRC")
  PS1="/mnt/c/Users/$WIN_USER/AppData/Local/Temp/deploy_gk_system.ps1"
  cat > "$PS1" <<EOF
\$ErrorActionPreference = 'Stop'
\$src  = '$WIN_SRC'
\$dest = 'C:\\Program Files\\Common Files\\VST3\\GlitchKnight.vst3'
if (Test-Path \$dest) { Remove-Item -Recurse -Force \$dest }
New-Item -ItemType Directory -Path "\$dest\\Contents\\x86_64-win" -Force | Out-Null
Copy-Item "\$src\\Contents\\x86_64-win\\Glitch Knight.vst3" "\$dest\\Contents\\x86_64-win\\GlitchKnight.vst3" -Force
Write-Host 'DEPLOY_OK'
EOF
  echo "Requesting UAC elevation (confirm the Windows prompt)..."
  powershell.exe -NoProfile -Command \
    "Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','C:\\Users\\$WIN_USER\\AppData\\Local\\Temp\\deploy_gk_system.ps1'"
  rm -f "$PS1"
  echo "moduleinfo.json skipped for system deploy (safe fallback)"
else
  rm -rf "$DEST"
  mkdir -p "$DEST/Contents/x86_64-win"
  cp "$SRC/Contents/x86_64-win/Glitch Knight.vst3" "$DEST/Contents/x86_64-win/GlitchKnight.vst3"

  # Optional moduleinfo.json via Wine helper with safe fallback.
  HELPER=$(find "$ROOT/build_win" -name 'juce_vst3_helper.exe' -type f 2>/dev/null | head -1 || true)
  if [[ -n "$HELPER" ]] && command -v wine >/dev/null 2>&1; then
    if wine "$HELPER" -create -version 1 -path "$DEST" -output "$DEST/Contents/moduleinfo.json" \
         >/dev/null 2>&1; then
      echo "moduleinfo.json generated via Wine"
    else
      echo "moduleinfo.json generation failed; continuing without it (safe fallback)"
    fi
  else
    echo "juce_vst3_helper.exe not found; continuing without moduleinfo.json (safe fallback)"
  fi
fi

SRC_MD5=$(md5sum "$SRC/Contents/x86_64-win/Glitch Knight.vst3" | awk '{print $1}')
DST_MD5=$(md5sum "$DEST/Contents/x86_64-win/GlitchKnight.vst3" | awk '{print $1}')
echo "source MD5: $SRC_MD5"
echo "dest   MD5: $DST_MD5"
if [[ "$SRC_MD5" != "$DST_MD5" ]]; then
  echo "ERROR: MD5 mismatch after deploy" >&2
  exit 5
fi
echo "Deploy OK"
