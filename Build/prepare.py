# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare the pinned tree without a Windows .git directory, secrets or local Git hooks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'Source'
BASE = '1ef8b809ef3be461288c6deb35c3fe7cb171cfd9'
MAC_LIB = '15fb54980d88e6e1a19ae050faf5fbbd1db6364c'
GITHUB = 'https://github.com/Shlok-Bhakta/3d-modeling-thingy-ios.git'
BLENDER = 'https://projects.blender.org/blender/blender.git'
MAC_URL = 'https://projects.blender.org/blender/lib-macos_arm64.git'
PACK = 'f40a68a3b8a54248618f70bf74127609eb65a8891939a89ab9fe03fe8619950a'
LOCKED = {
    'R03.patch':'f0eae2f27f465c1e0d1f61e3b83ebc25f75dd205d5b5d5b9a8807a90df7acaae',
    'modified.json':'fc2b83da0b852cee17618144b029b78cf809391ec9ce06e9036b5ca31b2c8856',
    'runtime.json':'e024d8c0b6c9432b88d1473215c1a7eca9b85ede7ddf33c6a72c2cc45c5fb00f',
}
ENV = dict(os.environ, GIT_LFS_SKIP_SMUDGE='1', GIT_TERMINAL_PROMPT='0', GCM_INTERACTIVE='Never')


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def sha(path):
    with path.open('rb') as handle:
        return hashlib.file_digest(handle,'sha256').hexdigest()


def git(directory, *argv, stdin=None, quiet=False):
    result = sp.run(['git', *argv], cwd=directory, env=ENV, stdin=stdin,
                    stdout=sp.PIPE if quiet else None, check=True)
    return result.stdout.decode('utf-8','replace').strip() if quiet else ''


def inputs():
    for f, digest in LOCKED.items():
        require(sha(HERE/f) == digest, '构建材料不匹配，请重新解压 '+f)
    return tuple(json.loads((HERE/f).read_bytes()) for f in ('modified.json','runtime.json'))


def check_source(engine, modified, runtime):
    require((engine/'.git').is_dir(), '目标目录已有其他内容，已保留 '+str(engine))
    require(git(engine,'rev-parse','HEAD',quiet=True)==BASE, '已存在的工程不是 R03 基线，已停止。')
    require(git(engine,'rev-parse','HEAD:lib/macos_arm64',quiet=True)==MAC_LIB, '主机库版本不一致')
    require(sha(engine/'build_files/ios/local_build.sh') ==
            '573a14c9139c1c417eccb21dfe976ea27e38da42e8a8173b472833313492dc66','本机构建脚本已变更')
    for name, digest in modified.items():
        path = engine/name
        require(path.is_file() and sha(path)==digest, '请检查本地改动，未覆盖 '+name)
    for name, item in runtime.items():
        path = engine/name
        require(path.is_file() and path.stat().st_size==item['size'] and sha(path)==item['sha256'],
                '运行资源缺失或不匹配 '+name)
    git(engine,'apply','--reverse','--check',str(HERE/'R03.patch'))
    git(engine,'diff','--check','HEAD')
    tracked = git(engine,'diff','--name-only','--ignore-submodules=all','HEAD',quiet=True).splitlines()
    extra = git(engine,'ls-files','--others','--exclude-standard',quiet=True).splitlines()
    require(set(tracked+extra)==set(modified),'发现额外的源码变动。为保留当前目录，停止自动构建。')
    print(f'验证完成  {len(modified)} 个改动文件，{len(runtime)} 项运行资源。',flush=True)


def populate(engine, modified, runtime):
    print('正在建立独立源码树  '+str(engine), flush=True)
    git(engine, 'init', '-q')
    git(engine, 'config','--local','core.autocrlf','false')
    if os.name=='nt':
        git(engine,'config','--local','core.longpaths','true')
    git(engine,'remote','add','origin',GITHUB)
    git(engine,'remote','add','blender-lfs',BLENDER)
    git(engine,'config','--local','remote.blender-lfs.lfsurl',BLENDER+'/info/lfs')
    git(engine,'lfs','install','--local','--skip-smudge')
    if SOURCE.exists():
        print('从随包源码恢复固定提交与 Git LFS 对象。',flush=True)
        pack = SOURCE/'Engine.pack'
        require(sha(pack)==PACK,'源码对象包校验失败')
        with pack.open('rb') as stream:
            git(engine,'index-pack','--stdin',stdin=stream,quiet=True)
        (engine/'.git/shallow').write_bytes((BASE+'\n').encode('ascii'))
        git(engine,'cat-file','-e',BASE+'^{commit}')
    else:
        print('联网版正在拉取固定提交。',flush=True)
        git(engine,'fetch','--no-tags','--depth=1','origin',BASE)
    git(engine,'checkout','--quiet','--detach',BASE)
    git(engine,'fsck','--connectivity-only','--no-dangling',BASE)
    require(len(git(engine,'ls-files',quiet=True).splitlines())==21308,'检出文件数量不符')
    if SOURCE.exists():
        for oid in {data['sha256'] for data in runtime.values()}:
            blob=SOURCE/'Objects'/oid
            require(sha(blob)==oid,'资源对象损坏 '+oid)
            dest=engine/'.git/lfs/objects'/oid[:2]/oid[2:4]/oid
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(blob,dest)
    else:
        git(engine,'lfs','fetch','--include=assets/**,release/datafiles/**,release/ios/**,scripts/**,release/darwin/**',
            '--exclude=','blender-lfs',BASE)
    # Limit checkout to the verified list. No tests/files corpus or other OS SDKs.
    names=list(runtime)
    for i in range(0,len(names),40):
        git(engine,'lfs','checkout',*names[i:i+40],quiet=True)
    git(engine,'apply','--check','--whitespace=error-all',str(HERE/'R03.patch'))
    git(engine,'apply',str(HERE/'R03.patch'))
    check_source(engine, modified, runtime)


def prepare(destination):
    modified,runtime = inputs()
    if not destination.exists():
        destination.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=destination.parent,prefix='r03-new-') as td:
            fresh=Path(td)/'Engine'
            fresh.mkdir()
            populate(fresh,modified,runtime)
            require(not destination.exists(),'目标被另一进程占用。')
            fresh.rename(destination)
    else:
        check_source(destination,modified,runtime)
    print('源码目录  '+str(destination),flush=True)


def host_libraries(engine):
    lib=engine/'lib/macos_arm64'
    url=git(engine,'config','-f','.gitmodules','--get','submodule.lib/macos_arm64.url',quiet=True)
    require(url==MAC_URL,'主机子模块地址不匹配')
    if not (lib/'.git').exists():
        git(engine,'-c','submodule.lib/macos_arm64.update=checkout','submodule','update','--init',
            '--depth','1','--','lib/macos_arm64')
    require(git(lib,'rev-parse','HEAD',quiet=True)==MAC_LIB,'lib/macos_arm64 已有不同版本，未改写。')
    def pending():
        return any(' - ' in x for x in git(lib,'lfs','ls-files',quiet=True).splitlines())
    if pending() or not (lib/'python').exists():
        git(lib,'lfs','pull','origin')
    require((lib/'python').is_dir() and not pending(),'主机依赖未完整下载，请联网重试。')
    print('macOS arm64 主机库已就绪  '+MAC_LIB, flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('engine',type=Path)
    parser.add_argument('--host',action='store_true')
    opt=parser.parse_args()
    try:
        prepare(opt.engine.resolve())
        if opt.host:
            host_libraries(opt.engine.resolve())
    except (OSError,RuntimeError,sp.CalledProcessError) as exc:
        sys.exit('构建准备失败  '+str(exc))
