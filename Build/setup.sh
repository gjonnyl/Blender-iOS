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
# Test the selected SDK and the default SDK before starting any dependency work.
probe_dir="$(mktemp -d "${TMPDIR:-/tmp}/r03-metal-probe.XXXXXX")"
trap 'rm -rf "$probe_dir"' EXIT
cat > "$probe_dir/probe.metal" <<'METAL'
#include <metal_stdlib>
using namespace metal;
kernel void r03_probe(device uint *out [[buffer(0)]], uint i [[thread_position_in_grid]]) {
    out[i] = i;
}
METAL
metal_probe() {
  xcrun --sdk iphoneos metal -c "$probe_dir/probe.metal" -o "$probe_dir/ios.air" &&
  xcrun metal -c "$probe_dir/probe.metal" -o "$probe_dir/default.air" &&
  test -s "$probe_dir/ios.air" && test -s "$probe_dir/default.air"
}
if ! metal_probe; then
  echo "Metal 编译探针失败；使用当前 Xcode 的真实路径重新安装官方组件。"
  active="$(xcode-select -p)"
  canonical="$(cd "$active" && pwd -P)"
  DEVELOPER_DIR="$canonical" xcodebuild -downloadComponent MetalToolchain
  xcrun --kill-cache
  metal_probe || { echo "Metal 编译器仍不可用，停止以避免浪费完整构建额度。"; exit 4; }
fi
echo "METAL PROBE PASSED: iphoneos and default SDK rendered AIR files."
echo "依赖准备结束。请启动 Build-iPhone.command。"
