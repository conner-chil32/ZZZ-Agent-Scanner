"""Find and download new versions of the app from GitHub.

This only receives. It asks for the public list of releases and for one release file, with the same
fixed request on every PC: no version number, account, settings, scans or cookies.
"""
import hashlib
import http.client
import json
import os
import re
import shutil
import ssl
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from agent_scanner import VERSION
from agent_scanner.paths import FROZEN, ROOT, UPDATES

REPO='conner-chil32/ZZZ-Agent-Scanner'
PAGE=f'https://github.com/{REPO}/releases'
API=f'https://api.github.com/repos/{REPO}/releases?per_page=20'
# GitHub refuses requests without a User-Agent. This one is the same for everyone.
HEADERS={'User-Agent':'AgentScanner'}
# Where GitHub keeps its release files. A redirect anywhere else is refused.
HOSTS={'api.github.com','github.com','release-assets.githubusercontent.com','objects.githubusercontent.com'}
SETUP='Windows-x64-Setup.exe'
LIST_LIMIT=8*1024*1024

class UpdateError(Exception):
    """Something to tell the user."""
class Cancelled(Exception):pass

@dataclass(frozen=True)
class Release:
    version:str
    page:str
    # The file for this PC. Empty when there is none, such as when running from source.
    name:str=''
    url:str=''
    size:int=0
    sha256:str=''

    @property
    def setup(self):
        return self.name.endswith(SETUP)

def number(tag):
    """A version as numbers to compare, or None. Accepts 0.10.1, v0.10.1 and v.0.9.0."""
    match=re.fullmatch(r'v?\.?(\d{1,6})\.(\d{1,6})\.(\d{1,6})',str(tag),re.ASCII)
    return tuple(map(int,match.groups())) if match else None

def package():
    """The end of the name of the file that replaces this copy of the app, or None from source."""
    if not FROZEN:return None
    if os.name!='nt':return 'Linux-x64.tar.gz'
    # Only the installer leaves an uninstaller beside the app.
    return SETUP if any(ROOT.glob('unins*.exe')) else 'Windows-x64.zip'

def allowed(url):
    parts=urlsplit(url)
    return parts.scheme=='https' and parts.hostname in HOSTS

class Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if not allowed(newurl):raise UpdateError('GitHub sent the app to an unexpected address, so nothing was downloaded.')
        return super().redirect_request(req,fp,code,msg,headers,newurl)

def context():
    result=ssl.create_default_context()
    # A packaged Linux build may look for certificates where its build machine kept them.
    system=Path('/etc/ssl/certs/ca-certificates.crt')
    if system.is_file():result.load_verify_locations(system)
    return result

def fetch(url,timeout=20):
    if not allowed(url):raise UpdateError('The download address is not on GitHub, so nothing was downloaded.')
    opener=urllib.request.build_opener(Redirects,urllib.request.HTTPSHandler(context=context()))
    return opener.open(urllib.request.Request(url,headers=HEADERS),timeout=timeout)

def explain(error):
    if isinstance(error,UpdateError):return error
    if isinstance(error,urllib.error.HTTPError):
        if error.code in (403,429):return UpdateError('GitHub is limiting requests from your network. Try again in an hour.')
        return UpdateError(f'GitHub answered with an error ({error.code}). Try again later.')
    if isinstance(getattr(error,'reason',error),ssl.SSLError):return UpdateError('A secure connection to GitHub could not be made.')
    if isinstance(error,(urllib.error.URLError,TimeoutError,ConnectionError,http.client.HTTPException)):
        return UpdateError('GitHub could not be reached. Check your internet connection.')
    return UpdateError(str(error) or type(error).__name__)

def newest(releases,suffix,current=VERSION):
    """The newest published release after this version, or None. Betas count: every release so far is one."""
    if not isinstance(releases,list):raise UpdateError('GitHub sent a list of versions the app could not read.')
    found=[(number(r.get('tag_name')),r) for r in releases if isinstance(r,dict) and not r.get('draft')]
    version,data=max((f for f in found if f[0]),key=lambda f:f[0],default=(None,None))
    if not version or version<=number(current):return None
    text='.'.join(map(str,version))
    page=f"{PAGE}/tag/{data['tag_name']}"
    name=f'AgentScanner-{text}-{suffix}' if suffix else ''
    assets=data.get('assets')
    for asset in assets if name and isinstance(assets,list) else ():
        if not isinstance(asset,dict) or asset.get('name')!=name:continue
        digest=re.fullmatch('sha256:([0-9a-f]{64})',str(asset.get('digest')))
        url,size=asset.get('browser_download_url'),asset.get('size')
        # Without GitHub's checksum the file could not be checked, so leave it to the release page.
        if digest and isinstance(url,str) and allowed(url) and type(size) is int and size>0:
            return Release(text,page,name,url,size,digest[1])
    return Release(text,page)

def check():
    """Ask GitHub for the newest release. Returns None when this version is up to date."""
    try:
        with fetch(API) as answer:raw=answer.read(LIST_LIMIT+1)
        if len(raw)>LIST_LIMIT:raise UpdateError('GitHub sent a list of versions the app could not read.')
        try:releases=json.loads(raw)
        except ValueError:raise UpdateError('GitHub sent a list of versions the app could not read.') from None
        return newest(releases,package())
    except (OSError,http.client.HTTPException) as error:raise explain(error) from error

def folder(release):
    """The installer is run from the app's own data. An archive is for the user to extract."""
    if release.setup:return UPDATES
    downloads=Path.home()/'Downloads'
    return downloads if downloads.is_dir() else Path.home()

def matches(path,release,stopped):
    if not path.is_file() or path.stat().st_size!=release.size:return False
    digest=hashlib.sha256()
    with path.open('rb') as file:
        while block:=file.read(1<<20):
            if stopped():raise Cancelled
            digest.update(block)
    return digest.hexdigest()==release.sha256

def download(release,progress=lambda part:None,stopped=lambda:False,into=None):
    """Save the release file, check it against GitHub's checksum and return its path."""
    into=Path(into or folder(release))
    path=into/release.name
    part=path.with_name(path.name+'.part')
    try:
        into.mkdir(parents=True,exist_ok=True)
        if matches(path,release,stopped):return path
        if shutil.disk_usage(into).free<release.size:
            raise UpdateError(f'There is not enough free space in {into}. The update needs {release.size/1e6:.0f} MB.')
        try:
            digest,done=hashlib.sha256(),0
            with fetch(release.url) as answer,part.open('wb') as file:
                while block:=answer.read(1<<18):
                    if stopped():raise Cancelled
                    done+=len(block)
                    if done>release.size:break
                    digest.update(block)
                    file.write(block)
                    progress(done/release.size)
            if done<release.size:raise UpdateError('The download was cut short. Try again.')
            if done!=release.size or digest.hexdigest()!=release.sha256:
                raise UpdateError('The download did not match the file on GitHub, so it was deleted. Try again.')
            os.replace(part,path)
        finally:part.unlink(missing_ok=True)
        return path
    except (OSError,http.client.HTTPException) as error:raise explain(error) from error

def install(path):
    """Open a downloaded installer. The app has to close for it to continue."""
    # The installer starts the new version, which must not take over this one's paths.
    env={k:v for k,v in os.environ.items() if k not in ('PLAYWRIGHT_BROWSERS_PATH','TESSDATA_PREFIX')}
    env['PYINSTALLER_RESET_ENVIRONMENT']='1'
    subprocess.Popen([str(path)],cwd=path.parent,env=env)

def tidy(everything=False):
    """Remove installers that have been used, or all of them. Raises OSError if one is in use."""
    for path in UPDATES.glob('AgentScanner-*'):
        match=re.fullmatch(rf'AgentScanner-([\d.]+)-{re.escape(SETUP)}(\.part)?',path.name)
        if match and (everything or match[2] or (number(match[1]) or (0,))<=number(VERSION)):path.unlink(missing_ok=True)
    if UPDATES.is_dir() and not any(UPDATES.iterdir()):UPDATES.rmdir()
