# Blender iOS R03 · Mac 构建

目标是 Apple Silicon Mac 上的 iPhone / iPad 真机构建，架构 arm64，工程部署目标为 iOS 18.0。随包有 R03 的空场景、横屏工作台、触摸输入和 Metal 改动。构建脚本使用 CMake、Ninja 和 Xcode 工具链。无需手工创建 Xcode 工程。

## 第一次使用

1. 在 Mac 上解压整个 ZIP，保留目录结构。准备完整 Xcode 和 Homebrew，先打开一次 Xcode 完成其组件初始化。上游检查至少 40 GiB 可用空间。这个数值是检查阈值，实际用量会随依赖和构建类型变化。
2. 尚未安装依赖时，先运行 Setup-Mac.command。它会用 Homebrew 安装缺失的工具，包括 Python 3.13、Git LFS、CMake、Ninja、ccache、Meson 等。缺少 iOS SDK 或 Metal 工具链时会调用 Xcode 下载组件。仅在主动运行此入口时安装。
3. 运行 Build-iPhone.command。它将验证源码、编译 arm64 检查程序的目标文件、运行 R03 专项测试、获取主机库，再构建依赖、代码生成工具和应用，最后打包并校验两个未签名 IPA。首次编译依赖可能耗时数小时。请保持网络、供电和磁盘空间充足。
4. 若双击无法打开，打开“终端”，输入 cd 和一个空格，把解压目录拖进窗口并回车。在此目录运行下方命令。无需关闭系统的安全保护。

~~~bash
bash Setup-Mac.command
bash Build-iPhone.command
~~~

## 目录与结果

| 路径 | 内容 |
| --- | --- |
| ~/Blender-iOS-R03/Engine | 还原后的源码，可直接查看和开发 |
| ~/Blender-iOS-R03/Logs | 每次的运行记录，last-log.txt 指向最近一次日志 |
| ~/Blender-iOS-R03/Build/Checks | iPhone 或模拟器的 arm64 试编译目标 |
| ~/Blender-iOS-R03/Build/device/app-build/bin/Blender.app | 真机应用目录 |
| ~/Blender-iOS-R03/Build/device/release/DevBlender-unsigned.ipa | 开发包 |
| ~/Blender-iOS-R03/Build/device/release/3D-Modeling-Thingy-unsigned.ipa | 使用上游发布名称和标识的包 |
| ~/Blender-iOS-R03/Build/device/release/SHA256SUMS.txt | 两个包通过校验后生成的哈希 |

两个 IPA 都使用相同的 R03 主程序，沿用上游不同图标和 Bundle ID。工程不含个人证书、描述文件或账号，不会自动签名、安装、发布或上传代码。设备安装前另需有效签名。重试时复用相同工作区和依赖缓存。若检测到本地源码改动，自动流程会停下以保护编辑，手动开发可使用源码目录内的 build_files/ios/local_build.sh。需另建干净工作区时在终端指定 IOSWB_WORK，例如下方命令。

~~~bash
IOSWB_WORK="$HOME/Blender-iOS-R03-B" bash Build-iPhone.command
~~~

## 选择构建方式

Source 和 Online 二选一。Source 的 Source/Engine.pack 和 Source/Objects 包含固定提交的 Git 数据与 224 项运行资源，解压后运行 prepare 即可在本机恢复源码。Online 首次通过 GitHub 和 Blender 的 Git LFS 服务下载。两个版本都会复核 19 项源码文件与 224 项资源，随后还要获取 lib/macos_arm64 和编译第三方依赖。两者均需在 Mac 上启动实际编译。未加入体量较大的其他系统库和完整上游测试素材。

| 可选命令 | 用途 |
| --- | --- |
| bash Build-iPhone.command doctor | 预检设备架构、编译工具、iOS SDK、Metal 和磁盘空间 |
| bash Build-iPhone.command prepare | 只还原源码与运行资源。需要 Git、Git LFS 和 Python 3.13 |
| bash Build-iPhone.command | 真机应用与两个未签名 IPA |
| bash Build-iPhone.command simulator | 另建模拟器应用，执行上游渲染测试 |
| bash Build-iPhone.command phone14 | 使用 iPhone 14 Pro 模拟器校验启动、最大化、工程存取与图形后端 |
| bash Build-iPhone.command tests | 获取上游审计所需标签并运行完整 iOS 单元测试集 |

模拟器流程另需可用的 iOS 模拟器运行时、Maestro 和 Java 17 或更高版本。真机构建不依赖模拟器。默认主程序编译并发为 4，依赖为 3，可用 IOSWB_JOBS 和 IOSWB_DEPS_JOBS 调低。建议先只构建真机，之后再按需启动模拟器，以减少磁盘占用。

## 来源和验证范围

- 上游 https://github.com/Shlok-Bhakta/3d-modeling-thingy-ios.git
- 固定基线 1ef8b809ef3be461288c6deb35c3fe7cb171cfd9
- lib/macos_arm64 固定子模块 15fb54980d88e6e1a19ae050faf5fbbd1db6364c
- 运行资源清单来自项目 Drive/runtime.csv，补丁是 Packages/Blender-iOS_0.3.0.patch 的逐字节副本。原始许可见 License 与还原后 Engine 中的许可文件。此为独立开发版本。
- Windows 已在分开的干净目录中测试两条源码恢复路径。Linux 已运行可移植的 C++ 编译和逻辑测试。macOS 的 Xcode 编译、链接、打包及设备运行尚待执行。

## GitHub CI

此仓库为独立的 R03 移植构建包（不是 Blender 基金会官方 iOS 发行版）。GitHub Actions 构建使用 Apple Silicon、iOS SDK 与上游固定提交；IPA 未签名，需合法设备签名才可安装。构建状态以实际 Actions 结果为准。
