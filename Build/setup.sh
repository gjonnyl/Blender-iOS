#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
set -euo pipefail
if ! command -v brew >/dev/null; then
  echo "缺少 Homebrew。请从 https://brew.sh/ 安装后重试。"
  exit 3
fi
if ! xcode-select -p | grep -q 'Xcode.app'; then
  echo "请先安装、打开完整 Xcode，在 Settings → Locations → Command Line Tools 选择 Xcode.app。"
  exit 3
fi
xcodebuild -version
packages=()
for formula in cmake ninja ccache meson autoconf automake bison flex yasm dos2unix pkgconf git-lfs python@3.13 libtool nasm; do
  if ! brew list --versions "$formula" >/dev/null 2>&1; then
    packages+=("$formula")
  fi
done
if [ "${#packages[@]}" -gt 0 ]; then
  printf '将使用 Homebrew 补齐以下工具：%s\n' "${packages[*]}"
  brew install "${packages[@]}"
fi
if ! xcrun --sdk iphoneos --show-sdk-path >/dev/null 2>&1; then
  xcodebuild -downloadPlatform iOS
fi
# A component status of "installed" alone did not guarantee that xcrun
# could actually compile Metal on Xcode 26.3 (OIDN failed after 95 min).
# Test both iPhoneOS and macOS before starting any dependency work.
probe_dir="$(mktemp -d "${TMPDIR:-/tmp}/r03-metal-probe.XXXXXX")"
trap 'rm -rf "$probe_dir"' EXIT
cat > "$probe_dir/probe.metal" <<'METAL'
#include <metal_stdlib>
using namespace metal;
kernel void r03_probe(device uint *out [[buffer(0)]], uint i [[thread_position_in_grid]]) {
    out[i] = i;
}
METAL
# Match the upstream local_build.sh toolchain selection used by deps/app.
# Keep the exact active DEVELOPER_DIR (including any required Xcode.app alias).
select_metal_toolchain() {
  if [ -z "${TOOLCHAINS:-}" ]; then
    TOOLCHAINS="$(xcodebuild -showComponent MetalToolchain 2>/dev/null | awk -F': ' '/Toolchain Identifier/ { print $2 }')"
  fi
  test -n "$TOOLCHAINS" || return 1
  export TOOLCHAINS
}
metal_probe_sdk() {
  local sdk="$1" minimum="$2" out="$probe_dir/$1"
  rm -f "$out.air" "$out.air.d" "$out.metallib"
  xcrun --sdk "$sdk" metal -c "$probe_dir/probe.metal" \
    -std=metal3.0 -fno-fast-math "-m${sdk}-version-min=$minimum" \
    -MD -MT "$out.air" -MF "$out.air.d" -o "$out.air" &&
  test -s "$out.air" && test -s "$out.air.d" &&
  xcrun --sdk "$sdk" metallib "$out.air" -o "$out.metallib" &&
  test -s "$out.metallib"
}
metal_probe() {
  select_metal_toolchain &&
  printf 'Metal probe: DEVELOPER_DIR=%s TOOLCHAINS=%s\n' "$(xcode-select -p)" "$TOOLCHAINS" &&
  metal_probe_sdk iphoneos 16.0 &&
  metal_probe_sdk macosx 13.0
}
if ! metal_probe; then
  echo "Metal 编译或链接探针失败；使用当前 Xcode 的真实路径重新安装官方组件。"
  active="$(xcode-select -p)"
  canonical="$(cd "$active" && pwd -P)"
  DEVELOPER_DIR="$canonical" xcodebuild -downloadComponent MetalToolchain
  xcrun --kill-cache
  # Re-select after installation, then test the same path used by the build.
  unset TOOLCHAINS
  metal_probe || { echo "Metal AIR/metallib 仍不可用，停止以避免浪费完整构建额度。"; exit 4; }
fi
echo "METAL PROBE PASSED: explicit upstream TOOLCHAINS, iphoneos and macosx AIR/dependency files/metallib."
if [ -n "${IOSWB_METAL_TOOLCHAIN_FILE:-}" ]; then
  printf '%s\n' "$TOOLCHAINS" > "$IOSWB_METAL_TOOLCHAIN_FILE"
fi
echo "依赖准备结束。请启动 Build-iPhone.command。"
