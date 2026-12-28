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
if ! xcodebuild -showComponent MetalToolchain 2>/dev/null | grep -q 'Status: installed'; then
  xcodebuild -downloadComponent MetalToolchain
fi
echo "依赖准备结束。请启动 Build-iPhone.command。"
