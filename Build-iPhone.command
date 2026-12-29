#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Keep this entry point compatible with the macOS system Bash.
set -euo pipefail
KIT="$(cd "$(dirname "$0")" && pwd -P)"
MODE="${1:-device}"
case "$MODE" in
  device|device-deps|device-resume|doctor|prepare|simulator|phone14|tests|setup) ;;
  *) echo 'bash Build-iPhone.command [device|device-deps|device-resume|doctor|prepare|simulator|phone14|tests|setup]'; exit 2 ;;
esac
if [ "$(uname -s)" != Darwin ] || [ "$(uname -m)" != arm64 ]; then
  echo "此入口面向 Apple Silicon Mac。请使用原生 arm64 终端。"
  exit 2
fi
WORK="${IOSWB_WORK:-$HOME/Blender-iOS-R03}"
case "$WORK" in
  /*) ;;
  *) echo "IOSWB_WORK 须使用绝对路径。"; exit 2 ;;
esac
case "$WORK" in
  *" "*) echo "部分依赖不支持有空格的编译目录，请把 IOSWB_WORK 改为无空格的绝对路径。"; exit 2 ;;
esac
mkdir -p "$WORK/Logs"
LOG="$WORK/Logs/$(date '+%Y%m%d-%H%M%S')-$MODE-$$.log"
echo "日志文件  $LOG"
echo "$LOG" > "$WORK/Logs/last-log.txt"
export PATH="/opt/homebrew/bin:/opt/homebrew/sbin:/opt/homebrew/opt/python@3.13/bin:$PATH"
export BLENDER_IOS_ROOT="$WORK/Build"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONUTF8=1
run_build() {
  if [ "$MODE" = setup ]; then
    /bin/bash "$KIT/Build/setup.sh"
    return
  fi
  if ! command -v python3.13 >/dev/null 2>&1; then
    echo "未找到 Python 3.13。请先运行 Setup-Mac.command。"; return 3
  fi
  # Use a workspace-local Python 3.13 virtual environment with pip for native
  # dependency builds. Never modify Homebrew's externally managed Python.
  if [ "$MODE" != prepare ]; then
    VENV="$WORK/.host-python-3.13"
    if [ ! -x "$VENV/bin/python3.13" ]; then
      python3.13 -m venv "$VENV" || { echo "无法建立独立 Python 3.13 环境。"; return 3; }
    fi
    if ! "$VENV/bin/python3.13" -m pip --version; then
      "$VENV/bin/python3.13" -m ensurepip --upgrade || { echo "独立 Python 环境内 pip 初始化失败。"; return 3; }
      "$VENV/bin/python3.13" -m pip --version || return 3
    fi
    export VIRTUAL_ENV="$VENV"
    export PATH="$VENV/bin:$PATH"
    hash -r
    echo "Python host build tool: $(command -v python3.13)"
  fi
  if [ -x /usr/bin/caffeinate ]; then
    /usr/bin/caffeinate -i "$(command -v python3.13)" -u "$KIT/Build/run.py" "$MODE" "$WORK"
  else
    python3.13 -u "$KIT/Build/run.py" "$MODE" "$WORK"
  fi
}
if run_build 2>&1 | tee "$LOG"; then
  echo "本次任务完成。日志  $LOG"
else
  build_rc=$?
  printf '任务中止，退出码 %s。保留了工程和缓存。请查看 %s\n' "${build_rc:-1}" "$LOG"
  exit "${build_rc:-1}"
fi
