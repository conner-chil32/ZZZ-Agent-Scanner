"""Native x64 release builder. Run with a clean Python 3.12 environment."""
import os, sys, shutil, subprocess, platform, re, tarfile, zipfile, json
from pathlib import Path

BASE=Path(__file__).resolve().parent
SRC=BASE/'src'
sys.path.insert(0,str(SRC))
from agent_scanner import VERSION
WIN=sys.platform=='win32'
NAME='AgentScanner'
SYSTEM='Windows' if WIN else 'Linux'
LABEL=f'{NAME}-{VERSION}-{SYSTEM}-x64'
DIST=BASE/'dist'
APP=DIST/NAME
OCR=APP/'runtime'/'ocr'
BROWSERS=APP/'runtime'/'browsers'
RELEASE=BASE/'release'
LICENSES=APP/'Notices'
def run(*args,**kw):
    subprocess.run([str(x) for x in args],check=True,**kw)

def linux_ocr(exe):
    # Resolve the native binary's dependency tree on this builder. Do not copy glibc.
    libs=OCR/'lib'
    libs.mkdir()
    shutil.copy2(exe,OCR/'tesseract-bin')
    info=subprocess.check_output(['ldd',exe],text=True)
    if 'not found' in info:raise RuntimeError(info)
    owners={'tesseract-ocr','tesseract-ocr-eng'}
    for line in info.splitlines():
        m=re.match(r'\s*(\S+) => (/\S+) ',line)
        if not m:continue
        name,location=m.groups()
        if re.match(r'lib(c|m|pthread|dl|rt|resolv|util|anl|mvec)\.so\.',name):continue
        shutil.copy2(location,libs/name)
        owner=subprocess.run(['dpkg-query','-S','*/'+name],capture_output=True,text=True)
        for row in owner.stdout.splitlines():owners.add(row.split(':')[0])
    for owner in owners:
        file=Path('/usr/share/doc')/owner/'copyright'
        if file.is_file():shutil.copy2(file,LICENSES/(owner+'.txt'))
    wrapper=OCR/'tesseract'
    wrapper.write_text("""#!/bin/sh
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export LD_LIBRARY_PATH="$here/lib"
export TESSDATA_PREFIX="$here/tessdata"
exec "$here/tesseract-bin" "$@"
""")
    wrapper.chmod(0o755)

def windows_ocr(exe):
    import pefile
    # Only copy DLLs reachable from Tesseract in the selected toolchain.
    local={p.name.lower():p for p in exe.parent.glob('*.dll')}
    todo=[exe];seen=set()
    while todo:
        file=todo.pop()
        if file.name.lower() in seen:continue
        seen.add(file.name.lower())
        shutil.copy2(file,OCR/file.name)
        with pefile.PE(str(file),fast_load=True) as pe:
            pe.parse_data_directories(directories=[pefile.DIRECTORY_ENTRY['IMAGE_DIRECTORY_ENTRY_IMPORT']])
            for entry in getattr(pe,'DIRECTORY_ENTRY_IMPORT',[]):
                dll=entry.dll.decode().lower()
                if dll in local:todo.append(local[dll])
    for file in exe.parent.glob('*LICENSE*'):
        if file.is_file():shutil.copy2(file,LICENSES/file.name)
    notices=exe.parent.parent/'share'/'licenses'
    if notices.is_dir():shutil.copytree(notices,LICENSES/'MSYS2')

def stage_ocr():
    binary=os.getenv('TESSERACT_CMD') or shutil.which('tesseract')
    if not binary:raise RuntimeError('Install Tesseract or set TESSERACT_CMD to the executable.')
    exe=Path(binary).resolve(strict=True)
    candidates=[exe.parent/'tessdata',exe.parent.parent/'share'/'tessdata']
    if WIN:candidates.append(BASE/"tools"/"tessdata")
    if not WIN:candidates.extend(Path('/usr/share/tesseract-ocr').glob('*/tessdata'))
    if os.getenv('TESSDATA_PREFIX'):candidates.insert(0,Path(os.environ['TESSDATA_PREFIX']))
    data=next((p/'eng.traineddata' for p in candidates if (p/'eng.traineddata').is_file()),None)
    if not data:raise RuntimeError('Set TESSDATA_PREFIX to the directory containing eng.traineddata')
    (OCR/'tessdata').mkdir(parents=True)
    shutil.copy2(data,OCR/'tessdata')
    (windows_ocr if WIN else linux_ocr)(exe)

def stage_files():
    # Explicit assets only. No account exports, edited configs, captures or browser profile.
    internal=APP/'_internal'
    for name in ['agents','fonts','slides','equipment','disc_drives','portraits']:
        dest=internal/name
        dest.mkdir(exist_ok=True)
        for f in (SRC/name).rglob('*'):
            if f.is_file() and f.suffix.lower() in ('.png','.webp','.jpg','.jpeg','.ttf','.txt'):
                target=dest/f.relative_to(SRC/name)
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(f,target)
    shutil.copytree(SRC/'audio',internal/'audio',dirs_exist_ok=True,ignore=lambda folder,names:[n for n in names if (Path(folder)/n).is_file() and not n.endswith('.wav')])
    (internal/'styles').mkdir(exist_ok=True)
    for f in (SRC/'styles').glob('*.css'):shutil.copy2(f,internal/'styles')
    for name in ['disc_drive_lookup.json','skin_lookup.json','icon.png','hanger.png','lock.png','str.png','soldier.jpg']:
        shutil.copy2(SRC/name,internal)
    shutil.copy2(SRC/'w_engine_lookup.json',APP)
    entries=json.loads((SRC/'w_engine_lookup.json').read_text('utf8'))
    (APP/'w_engines').mkdir()
    for row in entries.values():
        f=Path(row['icon'])
        if f.parent!=Path('w_engines') or f.suffix.lower()!='.png':raise ValueError(f)
        shutil.copy2(SRC/f,APP/f)
    shutil.copy2(BASE/'Read-Me.txt',APP)
    shutil.copy2(BASE/'LICENSE',APP/'LICENSE.txt')
    shutil.copy2(BASE/'Notices.txt',LICENSES)
    shutil.copy2(BASE/"tools"/"English-OCR.txt",LICENSES)
    import importlib.metadata
    for package in ['numpy','scipy','Pillow','playwright','greenlet','pyee','pyinstaller']:
        try:dist=importlib.metadata.distribution(package)
        except importlib.metadata.PackageNotFoundError:
            # Only older Playwright releases depend on pyee.
            if package=='pyee':continue
            raise
        for f in dist.files or ():
            if 'license' in f.name.lower() or 'notice' in f.name.lower():
                source=Path(dist.locate_file(f))
                if source.is_file():shutil.copy2(source,LICENSES/(package+'-'+source.name))
    run(sys.executable,'-m','pip','freeze',stdout=(LICENSES/'build-versions.txt').open('w'))
    if not WIN:
        node=internal/'playwright'/'driver'/'node'
        node.chmod(0o755)
        wrapper=APP/'runtime'/'node-launcher'
        wrapper.write_text("""#!/bin/sh
export LD_LIBRARY_PATH="${LD_LIBRARY_PATH_ORIG:-}"
exec "$(dirname "$0")/../_internal/playwright/driver/node" "$@"
""")
        wrapper.chmod(0o755)

def archive():
    RELEASE.mkdir(exist_ok=True)
    if WIN:
        path=RELEASE/(LABEL+'.zip')
        with zipfile.ZipFile(path,'w',zipfile.ZIP_DEFLATED,compresslevel=5) as z:
            # No top-level folder: Windows "Extract All" already creates one.
            for f in APP.rglob('*'):
                if f.is_file():z.write(f,f.relative_to(APP))
    else:
        path=RELEASE/(LABEL+'.tar.gz')
        with tarfile.open(path,'w:gz',compresslevel=5) as z:z.add(APP,arcname=LABEL)
    print('Ready to share:',path)

def main():
    if platform.machine().lower() not in ('amd64','x86_64') or sys.platform not in ('win32','linux'):
        raise SystemExit('Use a Windows or Linux x64 build machine.')
    os.chdir(BASE)
    run(sys.executable,'-m','PyInstaller','--clean','--noconfirm','--onedir','--windowed',
        '--noupx','--name',NAME,'--icon',SRC/'icon.ico','--collect-all','playwright','--hidden-import','PIL._tkinter_finder','--paths',SRC,SRC/'launch.py')
    LICENSES.mkdir()
    stage_ocr()
    stage_files()
    env=dict(os.environ,PLAYWRIGHT_BROWSERS_PATH=str(BROWSERS))
    run(sys.executable,'-m','playwright','install','chromium',env=env)
    shutil.rmtree(BROWSERS/'.links',ignore_errors=True)
    # Launch from outside the source tree, without build-time OCR/browser overrides.
    env=dict(os.environ)
    for k in ('TESSERACT_CMD','TESSDATA_PREFIX','PLAYWRIGHT_BROWSERS_PATH','PYTHONPATH','PYTHONHOME'):
        env.pop(k,None)
    exe=APP/('AgentScanner.exe' if WIN else 'AgentScanner')
    test=[str(exe),'--self-test']
    if not WIN and not os.environ.get('DISPLAY'):test=['xvfb-run','-a',*test]
    run(*test,cwd=DIST,env=env,timeout=180)
    archive()

if __name__=='__main__':main()
