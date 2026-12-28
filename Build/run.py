# SPDX-License-Identifier: GPL-3.0-or-later
"""R03 build driver. No credentials, uploads or signing."""
from pathlib import Path
import fcntl
import os
import platform
import plistlib
import shutil
import subprocess as sp
import sys
import zipfile
from prepare import HERE, MAC_LIB, BASE, inputs, prepare, host_libraries, require, sha

def run(args, cwd=None, env=None):
    print('\n→', ' '.join(map(str,args)),flush=True)
    sp.run(list(map(str,args)), cwd=cwd, env=env,check=True)


def preflight(work, sdk):
    tools='git git-lfs cmake ninja ccache meson autoconf automake bison flex yasm dos2unix pkgconf libtool python3.13 xcodebuild xcrun unzip'.split()
    missing = [s for s in tools if not shutil.which(s)]
    require(not missing,'缺少 '+', '.join(missing)+'。先运行 Setup-Mac.command。')
    run([sys.executable, '-m', 'pip', '--version'])
    run(['xcodebuild','-version'])
    run(['xcrun','--sdk',sdk,'--show-sdk-version'])
    tools=sp.check_output(['xcodebuild','-showComponent','MetalToolchain'],text=True)
    require('Status: installed' in tools,'需要在 Xcode 中安装 Metal Toolchain，或运行 Setup-Mac.command。')
    free=shutil.disk_usage(work).free // 2**30
    print('可用空间', free, 'GiB')
    require(free>=40,'上游构建要求保留至少 40 GiB 可用空间。')
    print('版本', BASE, '主机子模块',MAC_LIB)


def arm64_check(binary):
    archs=sp.check_output(['xcrun','lipo','-archs',str(binary)], text=True).split()
    require('arm64' in archs, '缺少 arm64 架构  '+str(binary))
    print('arm64 验证成功  '+str(binary))


def check_sdk(engine, sdk, work):
    triple='arm64-apple-ios18.0' + ('-simulator' if sdk=='iphonesimulator' else '')
    out=work/'Build'/'Checks'
    out.mkdir(parents=True,exist_ok=True)
    sysroot=sp.check_output(['xcrun','--sdk',sdk,'--show-sdk-path'],text=True).strip()
    obj=out/(sdk+'-R03.o')
    run(['xcrun','--sdk',sdk,'clang++','-target',triple,'-isysroot',sysroot,'-std=c++17',
         '-Wall','-Wextra','-I',engine/'intern/ghost/intern','-I',engine/'source/blender/windowmanager/intern',
         '-c',HERE/'arm64_probe.cc','-o',obj],cwd=engine)
    arm64_check(obj)
    # All tests here are R03-specific, including host compilation of portable C++.
    run([sys.executable,'-m','unittest','discover','-s','build_files/ios/tests',
         '-p','test_ioswb_*.py','-v'],cwd=engine)


def check_ipas(folder):
    expected=inputs()[0]['scripts/startup/ios_touch_workbench.py']
    results=[]
    for name,identity in [('DevBlender','test.blenderfoundation.blender.ios.dev'),
                          ('3D-Modeling-Thingy','test.blenderfoundation.blender.ios')]:
        p=folder/(name+'-unsigned.ipa')
        with zipfile.ZipFile(p) as archive:
            require(archive.testzip() is None,'IPA CRC 错误 '+p.name)
            prefix='Payload/Blender.app/'
            info=plistlib.loads(archive.read(prefix+'Info.plist'))
            require(info.get('CFBundleIdentifier')==identity,'Bundle ID 与上游打包设定不一致')
            require(archive.getinfo(prefix+'Blender').file_size>0,'缺少可执行文件')
            mod=[n for n in archive.namelist() if n.startswith(prefix) and
                 n.endswith('/scripts/startup/ios_touch_workbench.py')]
            require(len(mod)==1,'没有在 IPA 里找到唯一的 R03 工具模块')
            import hashlib
            require(hashlib.sha256(archive.read(mod[0])).hexdigest()==expected,'随身建模模块不匹配')
        results.append(sha(p)+'  '+p.name)
    (folder/'SHA256SUMS.txt').write_text('\n'.join(results)+'\n',encoding='utf-8')
    print('\n两个未签名 IPA 已通过完整性检查。签名后才能安装。\n',folder)
    print('\n'.join(results))


def build(mode,work):
    source=work/'Engine'
    if mode=='prepare':
        prepare(source)
        return
    target='simulator' if mode in ('simulator','phone14') else 'device'
    sdk='iphoneos' if target=='device' else 'iphonesimulator'
    preflight(work,sdk)
    if mode=='doctor':
        print('本机工具预检通过。还未下载主机库或构建应用。')
        return
    prepare(source)
    check_sdk(source,sdk,work)
    print('正在准备 Apple Silicon 主机库，首次需要联网。',flush=True)
    host_libraries(source)
    def stage(*steps,extra=None):
        run(['/bin/bash','build_files/ios/local_build.sh','--target',target,
             '--jobs',os.environ.get('IOSWB_JOBS','4'),'--deps-jobs',os.environ.get('IOSWB_DEPS_JOBS','3'),
             *steps],cwd=source, env=dict(os.environ,**(extra or {})))
    stage('doctor')
    if mode=='tests':
        # Auditing donor branches uses the upstream release tags.
        stage('fetch','test')
        return
    stage('deps')
    stage('host-tools')
    stage('app')
    app=work/'Build'/target/'app-build/bin/Blender.app'
    require((app/'Blender').is_file(),'未找到 Blender.app 主程序')
    arm64_check(app/'Blender')
    print('已生成应用',app)
    if target=='device':
        stage('ipa')
        check_ipas(work/'Build/device/release')
    elif mode=='phone14':
        stage('ui','--ui-case','first-launch-iphone',extra={'IOSWB_IPHONE_MODEL':'iPhone 14 Pro'})
    else:
        stage('smoke')


def main():
    mode=sys.argv[1]
    work=Path(sys.argv[2]).resolve()
    require(mode in {'device','doctor','prepare','simulator','phone14','tests'},'未知构建目标')
    require(sys.platform=='darwin' and platform.machine()=='arm64','请在 Apple Silicon Mac 上运行。')
    require(sys.version_info[:2]==(3,13),'请使用 Python 3.13。')
    os.environ['BLENDER_IOS_ROOT']=str(work/'Build')
    for v in ('IOSWB_JOBS','IOSWB_DEPS_JOBS'):
        if v in os.environ:
            require(os.environ[v].isdigit() and int(os.environ[v])>0, v+' 必须为正整数')
    work.mkdir(parents=True,exist_ok=True)
    print('工作目录',work)
    with (work/'build.lock').open('a') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise RuntimeError('该目录已在构建，请等待原任务结束。') from None
        build(mode,work)


if __name__=='__main__':
    try:
        main()
    except (sp.CalledProcessError, OSError, RuntimeError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        sys.exit('执行失败  '+str(exc))
