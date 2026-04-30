#!/bin/bash
# build.sh — Compile the InterviewIQ ScreenCaptureKit audio capture helper
#
# Prerequisites:
#   - Xcode Command Line Tools: xcode-select --install
#   - macOS 13.0+
#
# Usage:
#   chmod +x build.sh && ./build.sh
#
# Output: ./capturer  (arm64 binary, or universal if x86_64 toolchain available)

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC="$SCRIPT_DIR/capturer.swift"
OUT="$SCRIPT_DIR/capturer"

FRAMEWORKS="-framework ScreenCaptureKit -framework AVFoundation -framework CoreMedia"
SWIFT_FLAGS="-O"

# ── Workaround for Swift 6.1 Command Line Tools bug ──────────────────────────
# CLT 16.x ships both module.modulemap and bridging.modulemap, both defining
# the SwiftBridging module — causing "redefinition of module" build errors.
# Fix: create a VFS overlay that maps module.modulemap to /dev/null.
VFS_FILE="$(mktemp /tmp/interviewiq_vfs_XXXXXX.yaml)"
cat > "$VFS_FILE" << 'YAML'
{
  "version": 0,
  "case-sensitive": false,
  "roots": [
    {
      "type": "directory",
      "name": "/Library/Developer/CommandLineTools/usr/include/swift",
      "contents": [
        {
          "type": "file",
          "name": "module.modulemap",
          "external-contents": "/dev/null"
        }
      ]
    }
  ]
}
YAML
# Only apply the overlay if the duplicate exists
VFS_OVERRIDE=""
if [ -f "/Library/Developer/CommandLineTools/usr/include/swift/module.modulemap" ] && \
   [ -f "/Library/Developer/CommandLineTools/usr/include/swift/bridging.modulemap" ]; then
    # Both exist — apply override to suppress the duplicate
    VFS_OVERRIDE="-vfsoverlay $VFS_FILE"
fi
# ─────────────────────────────────────────────────────────────────────────────

echo "Building InterviewIQ capturer..."

if ! command -v swiftc &>/dev/null; then
    echo "ERROR: swiftc not found. Install Xcode Command Line Tools:"
    echo "  xcode-select --install"
    rm -f "$VFS_FILE"
    exit 1
fi

ARM_OUT="$SCRIPT_DIR/.capturer_arm64"
X86_OUT="$SCRIPT_DIR/.capturer_x86_64"
ARM_OK=false
X86_OK=false

echo "  → arm64..."
if swiftc "$SRC" -o "$ARM_OUT" $FRAMEWORKS $SWIFT_FLAGS \
    -target arm64-apple-macos13.0 $VFS_OVERRIDE 2>&1; then
    ARM_OK=true
fi

echo "  → x86_64..."
if swiftc "$SRC" -o "$X86_OUT" $FRAMEWORKS $SWIFT_FLAGS \
    -target x86_64-apple-macos13.0 $VFS_OVERRIDE 2>&1; then
    X86_OK=true
fi

rm -f "$VFS_FILE"

if $ARM_OK && $X86_OK; then
    echo "  → lipo universal binary..."
    lipo -create "$ARM_OUT" "$X86_OUT" -output "$OUT"
    rm -f "$ARM_OUT" "$X86_OUT"
    echo "Built universal binary: $OUT"
elif $ARM_OK; then
    mv "$ARM_OUT" "$OUT"
    rm -f "$X86_OUT" 2>/dev/null || true
    echo "Built arm64 binary: $OUT"
elif $X86_OK; then
    mv "$X86_OUT" "$OUT"
    rm -f "$ARM_OUT" 2>/dev/null || true
    echo "Built x86_64 binary: $OUT"
else
    echo "ERROR: Compilation failed."
    exit 1
fi

echo ""
echo "Usage:"
echo "  $OUT --output /tmp/interview_<session_id>.wav [--app 'Google Chrome']"
echo "  Send SIGTERM/SIGINT to stop and flush the WAV file."
